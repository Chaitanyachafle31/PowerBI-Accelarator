import {
  BookOpen,
  ClipboardCheck,
  Code2,
  Database,
  FileText,
  GitFork,
  Home,
  LayoutGrid,
  Palette,
  type LucideIcon,
} from "lucide-react";

export type FeatureKey =
  | "home"
  | "data-modeler"
  | "wireframer"
  | "dashscriber"
  | "themer"
  | "report-analyser"
  | "pbix-visualiser"
  | "snipper"
  | "blogs";

export interface FeatureNavItem {
  key: FeatureKey;
  label: string;
  status: "live" | "planned";
  eyebrow: string;
  header: string;
  subheader: string;
  highlights?: string[];
  icon: LucideIcon;
}

export const FEATURE_NAV_ITEMS: FeatureNavItem[] = [
  {
    key: "home",
    label: "Home",
    status: "live",
    eyebrow: "Workspace Overview",
    header: "Power BI Model Assessment Hub",
    subheader:
      "Upload a .pbix or .pbit file to run deterministic best-practice checks, inspect relationships, and visualize VertiPaq memory usage.",
    icon: Home,
  },
  {
    key: "data-modeler",
    label: "Data Modeler",
    status: "live",
    eyebrow: "Schema & Relationships",
    header: "Semantic Model & Relationship Modeler",
    subheader:
      "Explore fact and dimension roles, active and inactive relationships, cardinality, cross-filter direction, and auto-date table clutter.",
    icon: GitFork,
  },
  {
    key: "wireframer",
    label: "Wireframer",
    status: "planned",
    eyebrow: "Design Planning",
    header: "Report Layout Wireframer",
    subheader:
      "Map out report-page visual hierarchies, KPI zones, and filter bars before building visuals in Power BI Desktop.",
    highlights: [
      "Grid-based canvas templates for executive, operational, and drill-through pages",
      "Annotation notes tied to semantic model tables and measures",
      "JSON and Markdown layout spec export for team handoffs",
    ],
    icon: LayoutGrid,
  },
  {
    key: "dashscriber",
    label: "DashScriber",
    status: "planned",
    eyebrow: "Documentation",
    header: "Model & Measure Documentation",
    subheader:
      "Generate clear, repeatable documentation for tables, measures, relationships, and audit findings directly from parsed metadata.",
    highlights: [
      "Deterministic model dictionary export from parsed semantic metadata",
      "Optional AI-assisted plain-language explanations layered on verified rules",
      "Change-summary notes comparing two audit snapshots",
    ],
    icon: FileText,
  },
  {
    key: "themer",
    label: "Themer",
    status: "planned",
    eyebrow: "Theme Engineering",
    header: "Accessible Power BI Theme Studio",
    subheader:
      "Design, preview, and validate Power BI JSON report themes with built-in light/dark color-contrast checks.",
    highlights: [
      "Light and dark palette preview with WCAG contrast verification",
      "Typography, card spacing, and visual-header defaults generator",
      "One-click export matching the Power BI theme JSON schema",
    ],
    icon: Palette,
  },
  {
    key: "report-analyser",
    label: "Report Analyser",
    status: "live",
    eyebrow: "Quality & Governance",
    header: "Best-Practice Report Analyser",
    subheader:
      "Review weighted health scores, 14 deterministic BPA rule findings, parser metadata coverage, and CSV/Markdown/JSON exports.",
    icon: ClipboardCheck,
  },
  {
    key: "pbix-visualiser",
    label: "PBIX Visualiser",
    status: "live",
    eyebrow: "VertiPaq Diagnostics",
    header: "PBIX Memory & Visualiser",
    subheader:
      "Inspect column dictionary, hash index, and data segment sizes alongside your schema graph for files up to 500 MiB.",
    icon: Database,
  },
  {
    key: "snipper",
    label: "Snipper",
    status: "planned",
    eyebrow: "Code Library",
    header: "DAX & Power Query Snipper",
    subheader:
      "Browse and copy vetted DAX patterns and Power Query (M) helper snippets with notes on performance trade-offs.",
    highlights: [
      "Safe-division, time-intelligence, and dynamic-title DAX templates",
      "Parameterized Power Query cleaning patterns with secret-free examples",
      "Quick copy-to-clipboard with clear usage caveats",
    ],
    icon: Code2,
  },
  {
    key: "blogs",
    label: "Blogs",
    status: "planned",
    eyebrow: "Learning Hub",
    header: "Semantic Modeling Guides & Notes",
    subheader:
      "Read concise engineering guides on star-schema design, VertiPaq compression heuristics, and each built-in audit rule.",
    highlights: [
      "Practical walkthroughs explaining why each rule fires and how to fix it",
      "Star-schema refactoring checklists and sizing heuristics",
      "Release notes for parser updates and new best-practice checks",
    ],
    icon: BookOpen,
  },
];
