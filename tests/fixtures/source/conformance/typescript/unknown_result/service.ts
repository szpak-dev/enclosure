export class ExampleService {
    value: (example: string, flag: boolean) => ExampleUnknown;
    execute(request: string): string { return request; }
}
