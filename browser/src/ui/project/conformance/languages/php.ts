import {
  annotated,
  angle,
  call,
  prefixed,
  symbol,
  type SignatureSyntax,
} from "./signature";
const variable = (name: string) => (name.startsWith("$") ? name : "$" + name);
export const php: SignatureSyntax = {
  generic: angle,
  noValue: "void",
  property: (name, type) => prefixed(symbol("property", variable(name)), type),
  parameter: (name, type) =>
    prefixed(symbol("parameter", variable(name)), type),
  method: (name, args, result) =>
    annotated(
      [
        ...symbol("keyword", "function"),
        " ",
        ...call(symbol("method", name), args),
      ],
      result,
    ),
};
