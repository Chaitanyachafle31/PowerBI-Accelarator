import type { LucideIcon } from "lucide-react";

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
  description: string;
  highlights?: string[];
  icon?: LucideIcon;
}

export const FEATURE_NAV_ITEMS: FeatureNavItem[] = [
  {
    key: "home",
    label: "Home",
    status: "live",
    description: "Upload a .pbix or .pbit file for an end-to-end deterministic model audit.",
  },
  {
    key: "data-modeler",
    label: "Data Modeler",
    status: "live",
    description: "Inspect table roles, star-schema relationships, cardinality, and auto-date clutter.",
  },
  {
    key: "wireframer",
    label: "Wireframer",
    status: "planned",
    description:
      "Plan report-page visual hierarchies, KPI zones, and filter placement before building in Power BI Desktop.",
    highlights: [
      "Grid-based canvas templates for executive, operational, and drill-through pages",
      "Annotation notes tied to semantic model tables and measures",
      "JSON/Markdown layout spec export for team handoffs",
    ],
  },
  {
    key: "dashscriber",
    label: "DashScriber",
    status: "planned",
    description:
      "Generate structured documentation for tables, measures, relationships, and model health findings.",
    highlights: [
      "Deterministic model dictionary export from parsed metadata",
      "Optional AI-assisted plain-language explanations layered on verified rules",
      "Change-summary notes comparing two audit snapshots",
    ],
  },
  {
    key: "themer",
    label: "Themer",
    status: "planned",
    description:
      "Design and validate accessible Power BI JSON report themes with WCAG contrast checks.",
    highlights: [
      "Light and dark palette preview with color-contrast verification",
      "Typography and visual-header defaults generator",
      "One-click export to Power BI theme JSON schema",
    ],
  },
  {
    key: "report-analyser",
    label: "Report Analyser",
    status: "live",
    description: "Review health scores, 14 deterministic best-practice findings, metadata coverage, and exports.",
  },
  {
    key: "pbix-visualiser",
    label: "PBIX Visualiser",
    status: "live",
    description: "Inspect VertiPaq dictionary, hash index, and data segment sizes for files up to 500 MiB.",
  },
  {
    key: "snipper",
    label: "Snipper",
    status: "planned",
    description:
      "Keep a curated library of vetted DAX patterns and Power Query (M) helper snippets.",
    highlights: [
      "Safe-division, time-intelligence, and dynamic-title DAX templates",
      "Parameterized Power Query cleaning patterns with secret-free examples",
      "Quick copy-to-clipboard with notes on performance trade-offs",
    ],
  },
  {
    key: "blogs",
    label: "Blogs",
    status: "planned",
    description:
      "Read concise guides and engineering notes on semantic modeling, VertiPaq compression, and BPA rules.",
    highlights: [
      "Practical walkthroughs for each built-in audit rule",
      "Star-schema refactoring checklists and sizing heuristics",
      "Release notes for parser updates and new best-practice checks",
    ],
  },
];
