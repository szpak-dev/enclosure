export type FormValues = Record<string, unknown>;

export type FormControl = {
  name: string;
  valueType?: "array" | "boolean" | "number";
};

export function readFormValues(
  formData: FormData,
  controls: readonly FormControl[],
  registeredValues: ReadonlyMap<string, unknown>,
): FormValues {
  const values = new Map<string, unknown>();
  for (const { name, valueType } of controls) {
    if (registeredValues.has(name)) {
      values.set(name, registeredValues.get(name));
      continue;
    }
    const entries = formData.getAll(name);
    if (valueType === "boolean") values.set(name, entries.length > 0);
    else if (valueType === "array" || entries.length > 1)
      values.set(
        name,
        entries.filter((value) => value !== ""),
      );
    else if (entries.length === 1) {
      const [value] = entries;
      values.set(
        name,
        valueType === "number" && value !== "" ? Number(value) : value,
      );
    }
  }
  return Object.fromEntries(values);
}
