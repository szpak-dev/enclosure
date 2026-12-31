import pytest
from django.contrib.auth.models import Permission, User
from django.http import HttpResponse
from django.test import Client

pytestmark = pytest.mark.django_db
SESSION = "/api/security/session"
LOGIN = SESSION + "/login"
LOGOUT = SESSION + "/logout"
SUMMARY = "/api/notifications/summary"
JSON = "application/json"
SIREN = "application/vnd.siren+json"


@pytest.fixture
def browser() -> Client:
    return Client(enforce_csrf_checks=True, headers={"Sec-Fetch-Mode": "cors"})


def assert_private(response: HttpResponse) -> None:
    assert {"private", "no-store"} <= {value.strip() for value in response["Cache-Control"].split(",")}


def bootstrap(browser: Client) -> str:
    response = browser.get(SESSION)
    assert response.status_code == 200
    assert response.json() == {"session": {"kind": "anonymous"}}
    assert "X-Session-User" not in response
    assert_private(response)
    return response.cookies["csrftoken"].value


def test_anonymous_browser_cannot_use_development_access_or_claim_an_account(browser: Client) -> None:
    assert browser.get("/siren/", headers={"Accept": SIREN}).status_code == 401
    assert browser.get("/api/").status_code == 401
    account = User.objects.create_user(username="example-member")
    claimed = browser.get(SUMMARY, headers={"X-Session-User": str(account.pk)})
    assert claimed.status_code == 401
    assert claimed.json()["reason_code"] == "account_changed"
    assert_private(claimed)


def test_personal_operations_require_a_session_even_in_local_development(client: Client) -> None:
    for response in (client.get(SUMMARY), client.post("/api/notifications/read-all")):
        assert response.status_code == 401
        assert response.json()["reason_code"] == "session_required"


@pytest.mark.parametrize("prefix,media", [("/api", JSON), ("/siren", SIREN)])
def test_login_requires_csrf_before_authentication(browser: Client, prefix: str, media: str) -> None:
    credentials = {"username": "example-member", "password": "example-input"}
    User.objects.create_user(**credentials)
    token = bootstrap(browser)
    login = prefix + "/security/session/login"
    for headers in ({}, {"X-CSRFToken": token, "Origin": "https://example.invalid"}):
        response = browser.post(login, credentials, content_type=JSON, headers={"Accept": media, **headers})
        assert response.status_code == 403
        assert response["X-CSRF-Refresh"] == "session_required"
        assert b"example-input" not in response.content
        bootstrap(browser)


@pytest.mark.parametrize("prefix,media", [("/api", JSON), ("/siren", SIREN)])
def test_session_write_requires_csrf_and_allows_explicit_retry(browser: Client, prefix: str, media: str) -> None:
    member = User.objects.create_user(username="example-member")
    browser.force_login(member)
    headers = {"Accept": media, "X-Session-User": str(member.pk)}
    target = prefix + "/notifications/read-all"
    denied = browser.post(target, headers=headers)
    assert denied.status_code == 403
    assert denied["X-CSRF-Refresh"] == "session_required"
    refreshed = browser.get(SESSION)
    allowed = browser.post(target, headers={**headers, "X-CSRFToken": refreshed.cookies["csrftoken"].value})
    assert allowed.status_code == 200
    assert allowed["X-Session-User"] == str(member.pk)
    assert_private(allowed)


@pytest.mark.parametrize(
    "username,password",
    [("", "example-input"), ("x" * 151, "example-input"), ("example-member", ""), ("example-member", "x" * 4097)],
    ids=["empty-name", "long-name", "empty-password", "long-password"],
)
def test_login_rejects_out_of_range_fields_without_echoing_input(browser: Client, username: str, password: str) -> None:
    headers = {"X-CSRFToken": bootstrap(browser)}
    response = browser.post(LOGIN, {"username": username, "password": password}, content_type=JSON, headers=headers)
    assert response.status_code == 422
    for value in (username, password):
        if value:
            assert value.encode() not in response.content
    bootstrap(browser)


@pytest.mark.parametrize("inactive_account_exists", [False, True], ids=["absent", "inactive"])
def test_unavailable_accounts_return_the_same_generic_error(browser: Client, inactive_account_exists: bool) -> None:
    credentials = {"username": "example-member", "password": "example-input"}
    if inactive_account_exists:
        User.objects.create_user(**credentials, is_active=False)
    response = browser.post(LOGIN, credentials, content_type=JSON, headers={"X-CSRFToken": bootstrap(browser)})
    assert response.status_code == 401
    assert response.json() == {"reason_code": "login_failed", "detail": "Authentication is required."}
    assert_private(response)
    bootstrap(browser)


def test_expired_session_requires_a_fresh_sign_in(browser: Client) -> None:
    member = User.objects.create_user(username="example-member")
    browser.force_login(member)
    headers = {"X-Session-User": str(member.pk)}
    assert browser.get(SUMMARY, headers=headers).status_code == 200
    session = browser.session
    session.set_expiry(-1)
    session.save()
    assert browser.get(SUMMARY, headers=headers).status_code == 401
    bootstrap(browser)


def test_session_refresh_tracks_name_and_both_review_permissions(browser: Client) -> None:
    member = User.objects.create_user(username="example-member")
    browser.force_login(member)
    read = Permission.objects.get(content_type__app_label="security", codename="invoke_read")
    approve = Permission.objects.get(content_type__app_label="security", codename="approve_operation")
    member.user_permissions.add(approve)
    assert browser.get(SESSION).json()["session"]["can_approve"] is False
    member.username = "example-reviewer"
    member.save()
    member.user_permissions.add(read)
    current = browser.get(SESSION).json()["session"]
    assert current["username"] == member.username
    assert current["can_approve"] is True
    member.user_permissions.remove(approve)
    assert browser.get(SESSION).json()["session"]["can_approve"] is False
    member.is_active = False
    member.save()
    assert browser.get(SUMMARY).status_code == 401
    bootstrap(browser)


def test_login_rotates_cookies_and_only_current_account_and_token_can_end_session(browser: Client) -> None:
    credentials = {"username": "x" * 150, "password": "y" * 4096}
    member = User.objects.create_user(**credentials)
    original_session = browser.session.session_key
    anonymous_token = bootstrap(browser)
    login = browser.post(LOGIN, credentials, content_type=JSON, headers={"X-CSRFToken": anonymous_token})
    assert login.status_code == 200
    expected = {"kind": "authenticated", "user_id": str(member.pk), "username": member.username, "can_approve": False}
    assert login.json() == expected
    assert_private(login)
    assert login["X-Session-User"] == str(member.pk)
    session_id = login.cookies["sessionid"].value
    token = login.cookies["csrftoken"].value
    assert session_id != original_session
    assert token != anonymous_token

    stale = browser.post(LOGOUT, headers={"X-CSRFToken": anonymous_token})
    assert stale.status_code == 403
    assert stale.json()["reason_code"] == "csrf_required"
    previous = User.objects.create_user(username="example-previous")
    changed = browser.post(LOGOUT, headers={"X-Session-User": str(previous.pk), "X-CSRFToken": token})
    assert changed.status_code == 401
    assert changed.json()["reason_code"] == "account_changed"
    current = browser.get(SESSION)
    assert current.json() == {"session": expected}
    assert_private(current)

    logout = browser.post(LOGOUT, headers={"X-Session-User": str(member.pk), "X-CSRFToken": token})
    assert logout.status_code == 200
    assert logout.json() == {"kind": "anonymous"}
    assert_private(logout)
    assert logout.cookies["sessionid"].value == ""
    bootstrap(browser)
    browser.cookies["sessionid"] = session_id
    assert browser.get(SUMMARY).status_code == 401
