import type { SchemaValueType } from "@/constants/value-types";
import type { Column } from "@tanstack/react-table";

export type Nullable<T> = {
    [P in keyof T]: T[P] | null;
};

interface ITreeNode {
    label?: string;
    value?: string | number;
    children?: ITreeNode[];
    [key: string]: any;
}

export interface ITag {
    id: number;
    title: string;
}

export interface ICategory {
    id: number;
    title: string;
}

export interface IPost {
    id: number;
    title: string;
    content: string;
    status: "published" | "draft" | "rejected";
    category: { id: number };
    tags: number[];
}

export interface ColumnButtonProps {
    column: Column<any, any>; // eslint-disable-line
}

export interface FilterElementProps {
    value: any; // eslint-disable-line
    onChange: (value: any) => void; // eslint-disable-line
}

interface IDepartment {
    id: number;
    name: string;
    parent_id?: number;
    created_at: string;
    path?: string;
    children?: IDepartment[];
    valid_state?: boolean;
}

interface IRole {
    id: number;
    name: string;
    code: string;
    description?: string;
    created_at: string;
    actions?: IAction[];
    valid_state?: boolean;
    data_scope?: number;
}

interface IAction {
    id: number;
    name: string;
    resource_id?: number;
    [key: string]: any;
}

interface IResource {
    id: number;
    name: string;
    key: string;
    actions?: IAction[];
    [key: string]: any;
}

interface IUser {
    id: number;
    login_name: string;
    user_name: string;
    created_at: string;
    last_login_date?: string;
    roles: IRole[];
    positions: IPostion[];
    is_active?: boolean;
    is_superuser?: boolean;
    email?: string;
    phone?: string;
    avatar_id?: number;
    department_id?: number;
    department?: IDepartment;
    gender_id?: number;
    gender?: IEnumOption;
}

interface IPostion {
    id: number;
    name: string;
    code: string;
    created_at: string;
    description?: string;
    valid_state?: boolean;
}

interface IEnum {
    id: number;
    name: string;
    key: string;
    description?: string;
    created_at: string;
    valid_state?: boolean;
    items?: IEnumOption[];
}

interface IEnumOption {
    key?: string;
    id: number;
    name: string;
    value: string;
    valid_state?: boolean;
    status?: boolean | null;
    is_default?: boolean | null;
    tag?: string | null;
    description?: string;
}

interface IParameter {
    id: number;
    name: string;
    key: string;
    value: string;
    description?: string;
    created_at: string;
    is_system?: boolean;
}

interface IFieldOption {
    value: any;
    label: string;
}

export type SchemeDataType =
    | "object"
    | "boolean"
    | "string"
    | "array"
    | "integer"
    | "null";

export interface UiFieldOption {
    label: string;
    value: string | number;
}

export interface UiValidation {
    minLength: number | null;
    maxLength: number | null;
    pattern: string | null;
    min: number | null;
    max: number | null;
    matches?: string | null;
}

/** Conditional display rule declared via `Field(visible_when=...)`. */
export interface UiVisibleWhen {
    field: string;
    equals?: unknown;
    in?: unknown[];
    notEmpty?: boolean;
}

/** One field of the UI schema contract (version 1). */
export interface UiField {
    name: string;
    type: SchemaValueType | null;
    label: string;
    labelKey: string;
    description?: string | null;
    required: boolean;
    default?: unknown;
    readOnly: boolean;
    exportable?: boolean;
    searchable?: boolean;
    filterable?: boolean;
    sortable?: boolean;
    sensitive?: boolean;
    visibleWhen?: UiVisibleWhen | null;
    hideInList: boolean;
    priority: number;
    options?: UiFieldOption[] | null;
    reference?: string | null;
    searchKey?: string | null;
    validation: UiValidation;
    item?: { fields: UiField[] } | null;
}

export interface UiSchema {
    version: number;
    module: string;
    kind: "list" | "create" | "edit";
    fields: UiField[];
}

export interface ILoginLog {
    id: number;
    trace_id: string;
    user_name?: string | null;
    user_id?: number | null;
    ip: string;
    user_agent: string;
    os?: string | null;
    browser?: string | null;
    device?: string | null;
    msg?: string | null;
    login_time: string;
    status: number;
}

/** One scheduled job declared in code, with its persisted settings. */
export interface IJob {
    id: number;
    job_id: string;
    trigger_type: string;
    crontab?: string | null;
    next_run_at?: string | null;
    enabled: boolean;
    last_run_at?: string | null;
    last_status?: string | null;
}

/** One sidebar menu row (database-driven menu). */
export interface IMenu {
    id: number;
    name: string;
    label_key: string;
    icon?: string | null;
    path?: string | null;
    sort: number;
    visible?: boolean | null;
    resource_key?: string | null;
    parent_id?: number | null;
}

/** A broadcast announcement (RuoYi-style notice). */
export interface IAnnouncement {
    id: number;
    title: string;
    body: string;
    pinned?: boolean | null;
    scope_type: string;
    scope_ids: number[];
    publisher_id?: number | null;
    created_at?: string | null;
    read: boolean;
}

/** One recorded run of a scheduled job. */
export interface IJobLog {
    id: number;
    job_id: string;
    started_at: string;
    ended_at?: string | null;
    status: string;
    error?: string | null;
    trace_id?: string | null;
}

/** One uploaded file, as listed by the attachment admin page. */ export interface IAttachmentAuthor {
    id?: number | null;
    user_name?: string | null;
    login_name?: string | null;
}

export interface IAttachmentFile {
    id: number;
    name: string;
    size?: number | null;
    extension?: string | null;
    mime_type?: string | null;
    path?: string | null;
    author_id?: number | null;
    author?: IAttachmentAuthor | null;
    is_used?: boolean | null;
    created_at?: string | null;
}

/** One login session, listed for its owner or for an administrator. */
export interface IApiToken {
    id: number;
    user_id: number;
    name: string;
    prefix: string;
    expires_at?: string | null;
    last_used_at?: string | null;
    valid_state?: boolean | null;
    created_at?: string | null;
}

export interface IApiTokenCreated extends IApiToken {
    token: string;
}

export interface ISession {
    sid: string;
    user_id: number;
    user_name?: string | null;
    login_name?: string | null;
    ip: string;
    user_agent: string;
    os?: string | null;
    browser?: string | null;
    device?: string | null;
    login_time: string;
    last_seen: string;
    current: boolean;
}

export interface IOperationLog {
    id: number;
    trace_id: string;
    user_name?: string | null;
    user_id?: number | null;
    method: string;
    title?: string | null;
    path: string;
    ip: string;
    user_agent: string;
    os?: string | null;
    browser?: string | null;
    device?: string | null;
    operation_desc?: string | null;
    operation_type?: number | null;
    target?: string | null;
    args?: Record<string, unknown> | null;
    code: string;
    msg?: string | null;
    cost_time: number;
    operation_time: string;
    status: number;
}

export interface IAuditChange {
    field: string;
    old: unknown;
    new: unknown;
}

export interface IAuditLog {
    id: number;
    trace_id?: string | null;
    entity: string;
    entity_id?: number | null;
    action: string;
    actor_id?: number | null;
    actor_name?: string | null;
    actor_type: string;
    changes?: IAuditChange[] | null;
    created_at: string;
}

/** Legacy pydantic JSON Schema, still served with `format=jsonschema`. */
interface IFieldSchema {
    name: string;
    title: string;
    type?: SchemeDataType;
    anyOf?: { type?: SchemeDataType; $ref?: string }[];
    valueType: SchemaValueType;
    description?: string;
    options?: IFieldOption[];
    schema?: Schema;
    items?: { $ref: string };
    default?: any;
    reference?: string;
    search_key?: string;
    priority?: number;
}

export interface Schema {
    title?: string;
    name: string;
    type?: SchemeDataType;
    description?: string;
    properties: Properties;
    required?: string[];
    $defs?: Record<string, Schema>;
}

export interface Properties {
    [key: string]: IFieldSchema;
}
