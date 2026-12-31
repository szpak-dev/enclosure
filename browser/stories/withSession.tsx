import type { Decorator } from "@storybook/react-vite";
import { SessionProvider } from "../src/app/providers/SessionProvider";
import { shell } from "./SessionFixtures";

export const withSession: Decorator = (Story) => (
  <SessionProvider shell={shell}>
    <Story />
  </SessionProvider>
);
