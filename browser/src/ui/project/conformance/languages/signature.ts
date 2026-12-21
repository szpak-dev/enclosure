export type TokenKind =
  "type" | "method" | "property" | "parameter" | "keyword";
export type Signature = (string | { kind: TokenKind; text: string })[];

export function symbol(kind: TokenKind, text: string): Signature {
  return [{ kind, text }];
}
export function signatureText(tokens: Signature): string {
  return tokens
    .map((token) => (typeof token === "string" ? token : token.text))
    .join("");
}
export function separated(parts: Signature[], separator = ", "): Signature {
  return parts.flatMap((part, index) => (index ? [separator, ...part] : part));
}
export function call(name: Signature, parameters: Signature[]): Signature {
  return [...name, "(", ...separated(parameters), ")"];
}
export interface SignatureSyntax {
  generic(name: Signature, args: Signature[]): Signature;
  property(name: string, type: Signature): Signature;
  parameter(name: string, type: Signature): Signature;
  method(name: string, parameters: Signature[], result: Signature): Signature;
  noValue: string;
}
export const angle = (name: Signature, args: Signature[]) => [
  ...name,
  "<",
  ...separated(args),
  ">",
];
export const square = (name: Signature, args: Signature[]) => [
  ...name,
  "[",
  ...separated(args),
  "]",
];
export const annotated = (name: Signature, type: Signature) =>
  type.length ? [...name, ": ", ...type] : name;
export const prefixed = (name: Signature, type: Signature) =>
  type.length ? [...type, " ", ...name] : name;
export const universalSyntax: SignatureSyntax = {
  generic: angle,
  parameter: (name, type) => annotated(symbol("parameter", name), type),
  property: (name, type) => annotated(symbol("property", name), type),
  noValue: "Void",
  method: (name, args, result) =>
    annotated(call(symbol("method", name), args), result),
};
