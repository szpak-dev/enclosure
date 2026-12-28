export class ExampleService {
    value: ExampleFirst & ExampleSecond;
    execute(request: string): string { return request; }
}
