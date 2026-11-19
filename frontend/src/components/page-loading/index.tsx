import React from "react";

import { CircularProgress } from "@mui/material";

const PageLoading = () => (
    <div style={{ paddingBlockStart: 100, textAlign: "center" }}>
        <CircularProgress />
    </div>
);

export { PageLoading };
