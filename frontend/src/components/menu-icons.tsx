import type { ComponentType, ReactNode } from "react";

import AccountTree from "@mui/icons-material/AccountTree";
import AdminPanelSettings from "@mui/icons-material/AdminPanelSettings";
import Badge from "@mui/icons-material/Badge";
import Campaign from "@mui/icons-material/Campaign";
import Category from "@mui/icons-material/Category";
import Dashboard from "@mui/icons-material/Dashboard";
import Event from "@mui/icons-material/Event";
import Extension from "@mui/icons-material/Extension";
import FactCheck from "@mui/icons-material/FactCheck";
import FolderOpen from "@mui/icons-material/FolderOpen";
import GridView from "@mui/icons-material/GridView";
import Login from "@mui/icons-material/Login";
import MenuBook from "@mui/icons-material/MenuBook";
import MonitorHeart from "@mui/icons-material/MonitorHeart";
import People from "@mui/icons-material/People";
import Person from "@mui/icons-material/Person";
import Policy from "@mui/icons-material/Policy";
import ReceiptLong from "@mui/icons-material/ReceiptLong";
import Rule from "@mui/icons-material/Rule";
import Schedule from "@mui/icons-material/Schedule";
import Settings from "@mui/icons-material/Settings";
import Storage from "@mui/icons-material/Storage";
import Subject from "@mui/icons-material/Subject";
import TaskAlt from "@mui/icons-material/TaskAlt";
import Toys from "@mui/icons-material/Toys";
import Tune from "@mui/icons-material/Tune";
import Widgets from "@mui/icons-material/Widgets";

/** Icon names stored on `sys_menu` rows, keyed by MUI icon component name. */
const ICONS: Record<string, ComponentType> = {
    AccountTree,
    AdminPanelSettings,
    Badge,
    Campaign,
    Category,
    Dashboard,
    Event,
    Extension,
    FactCheck,
    FolderOpen,
    GridView,
    Login,
    MenuBook,
    MonitorHeart,
    People,
    Person,
    Policy,
    ReceiptLong,
    Rule,
    Schedule,
    Settings,
    Storage,
    Subject,
    TaskAlt,
    Toys,
    Tune,
    Widgets,
};

/** Render a stored icon name; unknown names fall back to the generic icon. */
export function menuIcon(name: string | null | undefined): ReactNode {
    const Icon = (name && ICONS[name]) || Widgets;
    return <Icon />;
}
