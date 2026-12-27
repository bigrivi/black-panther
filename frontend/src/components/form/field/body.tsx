import { FC, PropsWithChildren } from "react";

import { styled } from "@mui/material";

const StyleFormFieldBody = styled("div")(() => ({
    flexGrow: 5,
    flexShrink: 1,
    flexBasis: 0,
}));

export const FormFieldBody: FC<PropsWithChildren> = ({ children }) => {
    return (
        <StyleFormFieldBody className="FormFieldBody-root">
            {children}
        </StyleFormFieldBody>
    );
};
