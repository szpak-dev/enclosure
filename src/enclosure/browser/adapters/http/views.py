from django.conf import settings
from django.urls import reverse
from django.views.generic import TemplateView
from modwire_hex.django import DjangoNinja, DjangoRequest

from ....shared.contracts.notifications import NoticeLimit
from ....shared.http.operations import ApprovalOperation, InboxOperation, SessionOperation
from ....shared.siren.service import SirenConfigurationService


class BrowserIndexView(TemplateView):
    template_name = "browser/index.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        context = super().get_context_data(**kwargs)
        namespace = DjangoNinja.api().urls_namespace
        navigation = DjangoRequest.resolve(self.request, SirenConfigurationService)
        context["approvals_target"] = navigation.browser_target(ApprovalOperation.FIND).removeprefix("#")
        context["inbox_target"] = navigation.browser_target(InboxOperation.FIND).removeprefix("#")
        context["page_limit"] = NoticeLimit.DEFAULT
        context["item_id_limit"] = NoticeLimit.ITEM_ID
        context["csrf_cookie"] = settings.CSRF_COOKIE_NAME
        context["csrf_header"] = settings.CSRF_HEADER_NAME.removeprefix("HTTP_").replace("_", "-")
        context["siren_root"] = settings.SIRENITY_ROOT
        context["session_target"] = reverse(f"{namespace}:{SessionOperation.CURRENT}")
        context["login_target"] = reverse(f"{namespace}:{SessionOperation.LOGIN}")
        context["logout_target"] = reverse(f"{namespace}:{SessionOperation.LOGOUT}")
        context["summary_target"] = reverse(f"{namespace}:{InboxOperation.SUMMARY}")
        return context
