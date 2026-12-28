export class ExampleService {
    value: (first: ExampleFirst, second: ExampleSecond) => string;
    execute(request: string): string { return request; }
}
