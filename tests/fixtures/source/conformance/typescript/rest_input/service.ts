export class ExampleService {
    value: (example: string, ...flags: boolean[]) => string;
    execute(request: string): string { return request; }
}
