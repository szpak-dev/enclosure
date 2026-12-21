<?php
class ExampleService {
    public bool|string $value;
    public function execute(string|bool $request): bool|string { return $request; }
}
