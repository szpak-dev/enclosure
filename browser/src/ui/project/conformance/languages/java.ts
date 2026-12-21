import {
  angle,
  call,
  prefixed,
  symbol,
  type SignatureSyntax,
} from "./signature";
export const java: SignatureSyntax = {
  generic: angle,
  noValue: "void",
  property: (name, type) => prefixed(symbol("property", name), type),
  parameter: (name, type) => prefixed(symbol("parameter", name), type),
  method: (name, args, result) =>
    prefixed(call(symbol("method", name), args), result),
};
