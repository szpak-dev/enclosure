<?php
class ExampleService {
    public callable $value;
    public function execute(string $request): string { return $request; }
}
