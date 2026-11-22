import { describe, expect, it } from "vitest";

import { render, screen } from "@testing-library/react";

import { MetricWidget, TableWidget } from "./widgets";

describe("dashboard widgets", () => {
    it("renders the metric value", () => {
        render(
            <MetricWidget
                config={{}}
                data={{ status: "ok", data: [{ label: null, value: 42 }] }}
            />
        );
        expect(screen.getByText("42")).toBeTruthy();
    });

    it("renders nothing numeric for a forbidden widget", () => {
        render(
            <MetricWidget config={{}} data={{ status: "forbidden", data: [] }} />
        );
        expect(screen.getByText("—")).toBeTruthy();
    });

    it("renders table rows", () => {
        render(
            <TableWidget
                config={{}}
                data={{
                    status: "ok",
                    data: [{ label: "alpha", value: 1 }],
                }}
            />
        );
        expect(screen.getByText("alpha")).toBeTruthy();
    });
});
