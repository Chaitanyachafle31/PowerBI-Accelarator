export type SourceFormat = "pbix" | "pbit" | "pbip";
export type RuleCategory = "Modeling" | "Performance" | "DAX" | "Formatting";
export type GradeBand = "A" | "B" | "C" | "D" | "F";
export type SeverityLabel = "Info" | "Medium" | "High" | "Critical";
export type TableRole = "fact" | "dimension" | "disconnected" | "auto_date" | "measures";
export type ObjectType = "model" | "table" | "column" | "relationship" | "measure";
export type ExportFormat = "csv" | "markdown" | "json";

export interface MetadataCapabilities {
  has_column_visibility: boolean;
  has_table_visibility: boolean;
  has_measure_format_string: boolean;
  has_vertipaq_stats: boolean;
  has_row_counts: boolean;
  has_power_query: boolean;
}

export interface Finding {
  rule_id: string;
  rule_name: string;
  category: RuleCategory;
  severity: 0 | 1 | 2 | 3;
  severity_label: SeverityLabel;
  object_type: ObjectType;
  object_ref: string;
  message: string;
  recommendation: string;
  evidence: Record<string, unknown>;
}

export interface SkippedRule {
  rule_id: string;
  rule_name: string;
  reason: string;
}

export interface CategoryScore {
  category: RuleCategory;
  score: number;
  penalty: number;
  finding_count: number;
}

export interface ScoreSummary {
  overall_score: number;
  grade: GradeBand;
  total_penalty: number;
  finding_count: number;
  counts_by_severity: Record<string, number>;
  category_scores: CategoryScore[];
}

export interface ModelStats {
  table_count: number;
  column_count: number;
  relationship_count: number;
  measure_count: number;
  calculated_column_count: number;
  power_query_count: number;
}

export interface AuditReport {
  schema_version: string;
  source_name: string;
  source_format: SourceFormat;
  file_size_bytes: number;
  stats: ModelStats;
  capabilities: MetadataCapabilities;
  score: ScoreSummary;
  findings: Finding[];
  skipped_rules: SkippedRule[];
  parser_notes: string[];
}

export interface HealthResponse {
  status: "ok";
  api_version: string;
  core_version: string;
  max_upload_bytes: number;
  supported_formats: SourceFormat[];
}

export interface RuleMetadata {
  rule_id: string;
  name: string;
  category: RuleCategory;
  severity: 0 | 1 | 2 | 3;
  severity_label: string;
  description: string;
  recommendation: string;
  applicable_formats: SourceFormat[];
}

export interface GraphNode {
  id: string;
  name: string;
  role: TableRole;
  is_hidden: boolean | null;
  column_count: number;
  calculated_column_count: number;
  measure_count: number;
  row_count: number | null;
  total_bytes: number;
  is_disconnected: boolean;
  is_auto_date: boolean;
  finding_count: number;
  max_severity: number | null;
  key_columns: string[];
  foreign_key_columns: string[];
}

export interface GraphEdge {
  id: string;
  from_table: string;
  from_column: string;
  to_table: string;
  to_column: string;
  cardinality: string | null;
  cross_filtering: string | null;
  is_active: boolean;
  is_bidirectional: boolean;
  is_many_to_many: boolean;
  has_issue: boolean;
}

export interface ModelGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface ColumnStatItem {
  table_name: string;
  column_name: string;
  data_type: string | null;
  cardinality: number | null;
  dictionary_bytes: number | null;
  hash_index_bytes: number | null;
  data_size_bytes: number | null;
  total_bytes: number;
  is_hidden: boolean | null;
  is_calculated: boolean;
}

export interface AuditResponse {
  report: AuditReport;
  graph: ModelGraph;
  top_columns: ColumnStatItem[];
  processing_ms: number;
}
