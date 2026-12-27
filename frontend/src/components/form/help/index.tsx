import { FC, PropsWithChildren } from "react";

import {
    FormHelperText as MUIFormHelperText,
    FormHelperTextProps,
    styled,
} from "@mui/material";

const FormHelperText = styled(MUIFormHelperText)(({ theme }) => ({
    "&.MuiFormHelperText-root": {
        marginLeft: 0,
    },
})) as typeof MUIFormHelperText;

export const FormHelp: FC<PropsWithChildren<FormHelperTextProps>> = ({
    children,
    ...rest
}) => {
    return <FormHelperText {...rest}>{children}</FormHelperText>;
};
