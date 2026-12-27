import Chip from "@mui/material/Chip";
import { useTranslate } from "@refinedev/core";

type Props = {
    value: number;
};

/** Both log tables store success as 1 and failure as 0. */
export const LogStatus = ({ value }: Props) => {
    const t = useTranslate();
    const success = value === 1;

    return (
        <Chip
            size="small"
            variant="outlined"
            color={success ? "success" : "error"}
            label={t(`logs.status.${success ? "success" : "failure"}`)}
        />
    );
};
