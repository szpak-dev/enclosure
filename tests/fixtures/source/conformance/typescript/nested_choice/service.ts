export class ExampleService {
    value: (example: string, flag: boolean) => string | ExampleUnknown;
    execute(request: string): string { return request; }
}
