import {
  call,
  prefixed,
  square,
  symbol,
  universalSyntax,
  type SignatureSyntax,
} from "./signature";
export const ruby: SignatureSyntax = {
  ...universalSyntax,
  generic: square,
  noValue: "void",
  parameter: (name, type) => prefixed(symbol("parameter", name), type),
  method: (name, args, result) => [
    ...symbol("keyword", "def"),
    " ",
    ...call([...symbol("method", name), ": "], args),
    ...(result.length ? [" -> ", ...result] : []),
  ],
};
