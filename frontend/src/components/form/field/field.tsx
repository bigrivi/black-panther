import { FC, PropsWithChildren } from "react";

import { Stack } from "@mui/material";

type FormFieldProps = {
    horizontal?: boolean;
};
export const FormField: FC<PropsWithChildren<FormFieldProps>> = ({
    horizontal,
    children,
}) => {
    return (
        <Stack
            className="FormField-root"
            direction={horizontal ? "row" : "column"}
        >
            {children}
        </Stack>
    );
};
