<?php
class ExampleService {
    public string|bool|int $value;
    public function execute(int|bool|string $request): string|bool|int { return $request; }
}
