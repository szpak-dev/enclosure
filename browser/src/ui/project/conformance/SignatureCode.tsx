import { Box, useComputedColorScheme } from "@mantine/core";
import type { Signature, TokenKind } from "./languages/signature";

const colors: Record<TokenKind, string> = {
  type: "teal",
  keyword: "grape",
  method: "blue",
  parameter: "red",
  property: "violet",
};

export function SignatureCode({ tokens }: { tokens: Signature }) {
  const scheme = useComputedColorScheme();
  const shade = scheme === "dark" ? 3 : 9;
  return (
    <Box component="code" ff="monospace">
      {tokens.map((token, index) =>
        typeof token === "string" ? (
          token
        ) : (
          <Box
            component="span"
            key={index}
            data-token={token.kind}
            c={`${colors[token.kind]}.${shade}`}
          >
            {token.text}
          </Box>
        ),
      )}
    </Box>
  );
}
