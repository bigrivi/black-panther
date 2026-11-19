import { FC, PropsWithChildren } from "react";

import { Stack } from "@mui/material";

type Props = {};

export const DrawerContent: FC<PropsWithChildren<Props>> = ({ children }) => {
    return (
        <Stack
            bgcolor="background.paper"
            padding="24px"
            sx={{ flex: 1, overflow: "auto" }}
        >
            {children}
        </Stack>
    );
};
