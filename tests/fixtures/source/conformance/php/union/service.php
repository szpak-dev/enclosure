<?php
class ExampleService {
    public string|int $value;
    public function execute(string $request): string { return $request; }
}
