<?php
class ExampleService {
    public ?string $value;
    public function execute(string $request): string { return $request; }
}
