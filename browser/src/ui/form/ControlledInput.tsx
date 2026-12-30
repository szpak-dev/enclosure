import { Templates } from "@rjsf/mantine";
import type { BaseInputTemplateProps } from "@rjsf/utils";

export function ControlledInput(props: BaseInputTemplateProps) {
  const Input = Templates.BaseInputTemplate;
  if (!Input) throw new Error("Missing Mantine input template.");
  return <Input {...props} value={props.value ?? ""} />;
}
