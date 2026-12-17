import type {
  Assertion,
  Coordinate,
  Finding,
  Identity,
  Outline,
  TypedName,
  TypeRef,
} from "./contracts";
import { java } from "./languages/java";
import { php } from "./languages/php";
import { python } from "./languages/python";
import { ruby } from "./languages/ruby";
import { typescript } from "./languages/typescript";
import {
  type Signature,
  type SignatureSyntax,
  call,
  separated,
  symbol,
  universalSyntax,
} from "./languages/signature";

const languages = new Map(
  Object.entries({ java, php, python, ruby, typescript }),
);
const identityKey = (identity: Identity) =>
  JSON.stringify([identity.namespace, identity.key]);
export const label = (name: string) =>
  name.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

export function facet(coordinate: Coordinate) {
  const member = coordinate.member;
  if (member.kind === "ParameterCoordinate")
    return `${label(coordinate.facet)} · ${member.operation}, parameter ${member.position + 1}`;
  return label(coordinate.facet);
}

export class Signatures {
  private names: Map<string, string>;
  constructor(types: Outline["types"]) {
    this.names = new Map(
      types.map((type) => [identityKey(type.identity), type.name]),
    );
  }
  private type(ref: TypeRef, syntax: SignatureSyntax): Signature {
    const name = symbol(
      "type",
      this.names.get(identityKey(ref.declaration)) ?? ref.declaration.key,
    );
    return ref.arguments.length
      ? syntax.generic(
          name,
          ref.arguments.map((arg) => this.type(arg, syntax)),
        )
      : name;
  }
  format(assertion: Assertion, language: string | null) {
    const syntax = languages.get(language ?? "") ?? universalSyntax;
    const typeOf = (item: TypedName) =>
      item.type.kind === "asserted"
        ? this.type(item.type.reference, syntax)
        : [];
    switch (assertion.kind) {
      case "file":
        return [assertion.path];
      case "class":
        return symbol("type", assertion.name);
      case "property":
        return syntax.property(assertion.name, typeOf(assertion));
      case "method": {
        const { name, parameters, result } = assertion.operation;
        return syntax.method(
          name,
          parameters.map((arg) => syntax.parameter(arg.name, typeOf(arg))),
          result.kind === "value"
            ? this.type(result.type, syntax)
            : result.kind === "no_value"
              ? symbol("keyword", syntax.noValue)
              : [],
        );
      }
    }
  }
  owners(names: string[]): Signature {
    return separated(
      names.map((name) => symbol("type", name)),
      ".",
    );
  }
  fact(fact: Finding["differences"][number]["expected"]) {
    switch (fact.kind) {
      case "NameFact":
        return symbol("property", fact.name);
      case "ParametersFact":
        return call(
          [],
          fact.names.map((name) => symbol("parameter", name)),
        );
      case "ResultFact":
        return [fact.has_value ? "Value" : "No value"];
      case "ExistenceFact":
        return [fact.present ? "Present" : "Absent"];
      case "TypeFact":
        return this.type(fact.reference, universalSyntax);
    }
  }
}
