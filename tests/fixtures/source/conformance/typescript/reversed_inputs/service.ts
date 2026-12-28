export class ExampleService {
    value: (flag: boolean, example: string) => string;
    execute(request: string): string { return request; }
}
