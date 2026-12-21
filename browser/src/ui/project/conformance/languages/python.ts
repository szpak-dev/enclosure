import {
  call,
  square,
  symbol,
  universalSyntax,
  type SignatureSyntax,
} from "./signature";
export const python: SignatureSyntax = {
  ...universalSyntax,
  generic: square,
  noValue: "None",
  method: (name, args, result) => [
    ...symbol("keyword", "def"),
    " ",
    ...call(symbol("method", name), args),
    ...(result.length ? [" -> ", ...result] : []),
  ],
};
