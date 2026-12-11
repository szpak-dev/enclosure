export class ExampleService {
    value: string;
    execute({request}: {request: string}): string { return request; }
}
