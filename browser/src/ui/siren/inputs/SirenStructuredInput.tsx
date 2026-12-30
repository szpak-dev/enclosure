import { ControlledInput } from "../../form/ControlledInput";
import { Stack } from "@mantine/core";
import type { IChangeEvent } from "@rjsf/core";
import RjsfForm from "@rjsf/mantine";
import type { RJSFSchema } from "@rjsf/utils";
import type { Field } from "@siren-js/client";
import { useState } from "react";
import type { FormSchemaProperty } from "../../form/FormSchema";
import { jsonSchemaValidator } from "../../form/JsonSchemaValidator";
import { useFormValue } from "../../form/FormValueRegistry";

export type SirenStructuredInputProps = {
  field: Field;
  schema: FormSchemaProperty;
  initialValue: object;
};

export function SirenStructuredInput({
  field,
  schema,
  initialValue,
}: SirenStructuredInputProps) {
  const [value, setValue] = useState<unknown>(field.value ?? initialValue);
  const publishValue = useFormValue(field.name, value);

  const updateValue = (event: IChangeEvent) => {
    const next = event.formData ?? initialValue;
    setValue(next);
    publishValue(next);
  };

  return (
    <Stack gap="xs">
      <RjsfForm
        templates={{ BaseInputTemplate: ControlledInput }}
        formData={value}
        idPrefix={field.name}
        onChange={updateValue}
        schema={{ ...schema, title: "" } as RJSFSchema}
        tagName="div"
        validator={jsonSchemaValidator}
      >
        <></>
      </RjsfForm>
    </Stack>
  );
}
