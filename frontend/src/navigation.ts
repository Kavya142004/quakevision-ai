import {
  Activity,
  Bell,
  Brain,
  GitCompare,
  LayoutDashboard,
  Map,
  MapPin,
  ScrollText,
  Settings,
  Users,
  type LucideIcon,
} from "lucide-react";

export const roles = ["analyst", "admin"];

type NavigationItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  roles?: string[];
};

export const navigation: NavigationItem[] = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard },
  { to: "/app/earthquakes", label: "Earthquakes", icon: MapPin },
  { to: "/app/estimates", label: "My estimates", icon: Activity },
  { to: "/app/damage", label: "Damage map", icon: Map },
  { to: "/app/compare", label: "Compare pictures", icon: GitCompare },
  { to: "/app/model", label: "How good is it?", icon: Brain },
  { to: "/app/users", label: "Users", icon: Users, roles: ["admin"] },
  { to: "/app/audit", label: "Audit log", icon: ScrollText, roles: ["admin"] },
  { to: "/app/notifications", label: "Notifications", icon: Bell },
  { to: "/app/settings", label: "Settings", icon: Settings },
];
