export class ExampleService {
    value: string | boolean | number;
    execute(request: number | boolean | string): string | boolean | number { return request; }
}
