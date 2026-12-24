import { useId, useMemo, useState } from "react";
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown, RotateCcw, Search } from "lucide-react";
import type { Finding, RuleCategory } from "../types";
import { severityClass } from "../format";

interface FindingsTableProps {
  findings: Finding[];
  onSelectFinding: (finding: Finding) => void;
}

const CATEGORIES: RuleCategory[] = ["Modeling", "Performance", "DAX", "Formatting"];

export function FindingsTable({ findings, onSelectFinding }: FindingsTableProps) {
  const captionId = useId();
  const [sorting, setSorting] = useState<SortingState>([
    { id: "severity", desc: true },
  ]);
  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [ruleFilter, setRuleFilter] = useState<string>("all");
  const [sortStatus, setSortStatus] = useState("");

  const ruleOptions = useMemo(() => {
    const map = new Map<string, string>();
    for (const f of findings) {
      if (!map.has(f.rule_id)) map.set(f.rule_id, f.rule_name);
    }
    return [...map.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  }, [findings]);

  const filteredFindings = useMemo(() => {
    const query = search.trim().toLowerCase();
    return findings.filter((f) => {
      if (severityFilter !== "all" && String(f.severity) !== severityFilter) {
        return false;
      }
      if (categoryFilter !== "all" && f.category !== categoryFilter) {
        return false;
      }
      if (ruleFilter !== "all" && f.rule_id !== ruleFilter) {
        return false;
      }
      if (query) {
        const hay =
          `${f.rule_id} ${f.rule_name} ${f.object_ref} ${f.message} ${f.recommendation}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });
  }, [findings, search, severityFilter, categoryFilter, ruleFilter]);

  const columns = useMemo<ColumnDef<Finding>[]>(
    () => [
      {
        id: "rule_id",
        accessorKey: "rule_id",
        header: "Rule",
        cell: ({ row }) => (
          <div className="min-w-0">
            <code className="block text-xs font-semibold">{row.original.rule_id}</code>
            <span className="text-xs" style={{ color: "var(--color-text-muted)" }}>
              {row.original.rule_name}
            </span>
          </div>
        ),
      },
      {
        id: "severity",
        accessorKey: "severity",
        header: "Severity",
        cell: ({ row }) => (
          <span className={`sev-badge ${severityClass(row.original.severity)}`}>
            {row.original.severity_label}
          </span>
        ),
      },
      {
        id: "category",
        accessorKey: "category",
        header: "Category",
        cell: ({ row }) => (
          <span
            className="inline-block rounded-md px-2 py-0.5 text-xs font-medium"
            style={{
              backgroundColor: "var(--color-surface-subtle)",
              color: "var(--color-text-muted)",
            }}
          >
            {row.original.category}
          </span>
        ),
      },
      {
        id: "object_ref",
        accessorKey: "object_ref",
        header: "Object",
        cell: ({ row }) => (
          <div className="max-w-xs">
            <span className="block font-mono text-xs break-all">
              {row.original.object_ref}
            </span>
            <span
              className="text-[11px] uppercase tracking-wider"
              style={{ color: "var(--color-text-muted)" }}
            >
              {row.original.object_type}
            </span>
          </div>
        ),
      },
      {
        id: "message",
        accessorKey: "message",
        header: "Summary",
        enableSorting: false,
        cell: ({ row }) => (
          <p className="m-0 max-w-md text-xs leading-relaxed">
            {row.original.message}
          </p>
        ),
      },
      {
        id: "actions",
        header: "Action",
        enableSorting: false,
        cell: ({ row }) => (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              onSelectFinding(row.original);
            }}
            className="rounded-md border px-2.5 py-1 text-xs font-medium cursor-pointer whitespace-nowrap"
            style={{
              borderColor: "var(--color-border)",
              backgroundColor: "var(--color-surface)",
              color: "var(--color-brand)",
            }}
          >
            Inspect
          </button>
        ),
      },
    ],
    [onSelectFinding]
  );

  const table = useReactTable({
    data: filteredFindings,
    columns,
    state: { sorting },
    onSortingChange: (updater) => {
      const next = typeof updater === "function" ? updater(sorting) : updater;
      setSorting(next);
      if (next.length > 0) {
        const active = next[0];
        const direction = active.desc ? "descending" : "ascending";
        setSortStatus(
          `Sorted by ${active.id.replace("_", " ")}, ${direction}, ${filteredFindings.length} findings`
        );
      } else {
        setSortStatus(`Sort cleared, ${filteredFindings.length} findings`);
      }
    },
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  const hasFilters =
    search.trim() !== "" ||
    severityFilter !== "all" ||
    categoryFilter !== "all" ||
    ruleFilter !== "all";

  const resetFilters = () => {
    setSearch("");
    setSeverityFilter("all");
    setCategoryFilter("all");
    setRuleFilter("all");
  };

  return (
    <div className="space-y-3">
      <div className="surface-card flex flex-col gap-3 p-4 lg:flex-row lg:items-center">
        <div className="relative flex-1 min-w-0">
          <Search
            size={15}
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2"
            style={{ color: "var(--color-text-muted)" }}
          />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search rule ID, table, column, measure, or message…"
            aria-label="Search findings"
            className="w-full rounded-lg border py-2 pr-3 pl-9 text-sm"
            style={{
              borderColor: "var(--color-border)",
              backgroundColor: "var(--color-surface-subtle)",
              color: "var(--color-text)",
            }}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by severity"
            value={severityFilter}
            onChange={(event) => setSeverityFilter(event.target.value)}
            className="rounded-lg border px-2.5 py-2 text-xs font-medium"
            style={{
              borderColor: "var(--color-border)",
              backgroundColor: "var(--color-surface-subtle)",
              color: "var(--color-text)",
            }}
          >
            <option value="all">All Severities</option>
            <option value="3">Critical</option>
            <option value="2">High</option>
            <option value="1">Medium</option>
            <option value="0">Info</option>
          </select>

          <select
            aria-label="Filter by category"
            value={categoryFilter}
            onChange={(event) => setCategoryFilter(event.target.value)}
            className="rounded-lg border px-2.5 py-2 text-xs font-medium"
            style={{
              borderColor: "var(--color-border)",
              backgroundColor: "var(--color-surface-subtle)",
              color: "var(--color-text)",
            }}
          >
            <option value="all">All Categories</option>
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by rule"
            value={ruleFilter}
            onChange={(event) => setRuleFilter(event.target.value)}
            className="max-w-52 rounded-lg border px-2.5 py-2 text-xs font-medium"
            style={{
              borderColor: "var(--color-border)",
              backgroundColor: "var(--color-surface-subtle)",
              color: "var(--color-text)",
            }}
          >
            <option value="all">All Rules</option>
            {ruleOptions.map(([id, name]) => (
              <option key={id} value={id}>
                {id} — {name}
              </option>
            ))}
          </select>

          {hasFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-2 text-xs font-medium cursor-pointer"
              style={{
                borderColor: "var(--color-border)",
                backgroundColor: "var(--color-surface)",
                color: "var(--color-text-muted)",
              }}
            >
              <RotateCcw size={13} aria-hidden="true" />
              Reset
            </button>
          )}
        </div>
      </div>

      <div className="flex items-center justify-between px-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
        <span>
          Showing <strong className="tabular-nums">{filteredFindings.length}</strong> of{" "}
          <strong className="tabular-nums">{findings.length}</strong> findings
        </span>
        <span>Click any row to inspect recommendation &amp; JSON evidence</span>
      </div>

      <div role="status" className="sr-only">
        {sortStatus}
      </div>

      {filteredFindings.length === 0 ? (
        <div className="surface-card p-10 text-center">
          <p className="m-0 text-sm font-medium">
            {findings.length === 0
              ? "No best-practice violations were detected."
              : "No findings match the current filters."}
          </p>
          {hasFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="mt-3 rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer"
              style={{
                borderColor: "var(--color-border)",
                backgroundColor: "var(--color-surface-subtle)",
                color: "var(--color-text)",
              }}
            >
              Clear filters
            </button>
          )}
        </div>
      ) : (
        <div
          tabIndex={0}
          role="region"
          aria-labelledby={captionId}
          className="ma-table-wrapper"
        >
          <table className="ma-table">
            <caption id={captionId} className="sr-only">
              Prioritized Power BI best-practice audit findings
            </caption>
            <thead>
              {table.getHeaderGroups().map((group) => (
                <tr key={group.id}>
                  {group.headers.map((header) => {
                    const canSort = header.column.getCanSort();
                    const sortDir = header.column.getIsSorted();
                    const ariaSort =
                      sortDir === "asc"
                        ? "ascending"
                        : sortDir === "desc"
                          ? "descending"
                          : undefined;

                    return (
                      <th key={header.id} scope="col" aria-sort={ariaSort}>
                        {canSort ? (
                          <button
                            type="button"
                            className="ma-sort-btn"
                            aria-description="Sortable"
                            onClick={header.column.getToggleSortingHandler()}
                          >
                            <span>
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                            </span>
                            {sortDir === "asc" ? (
                              <ArrowUp className="ma-sort-icon" aria-hidden="true" />
                            ) : sortDir === "desc" ? (
                              <ArrowDown className="ma-sort-icon" aria-hidden="true" />
                            ) : (
                              <ArrowUpDown className="ma-sort-icon" aria-hidden="true" />
                            )}
                          </button>
                        ) : (
                          flexRender(header.column.columnDef.header, header.getContext())
                        )}
                      </th>
                    );
                  })}
                </tr>
              ))}
            </thead>
            <tbody>
              {table.getRowModel().rows.map((row) => (
                <tr
                  key={row.id}
                  onClick={() => onSelectFinding(row.original)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelectFinding(row.original);
                    }
                  }}
                  tabIndex={0}
                >
                  {row.getVisibleCells().map((cell, index) => {
                    const content = flexRender(
                      cell.column.columnDef.cell,
                      cell.getContext()
                    );
                    return index === 0 ? (
                      <th key={cell.id} scope="row" className="text-start">
                        {content}
                      </th>
                    ) : (
                      <td key={cell.id}>{content}</td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
