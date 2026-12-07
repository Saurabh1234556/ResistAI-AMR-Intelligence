import { useMemo, useState } from "react";
import { Search } from "lucide-react";

interface Column<T> {
  key: keyof T | string;
  label: string;
  render?: (row: T) => React.ReactNode;
}

export function DataTable<T extends Record<string, unknown>>({
  rows,
  columns,
  searchPlaceholder = "Filter rows...",
  maxRows = 50,
}: {
  rows: T[];
  columns: Column<T>[];
  searchPlaceholder?: string;
  maxRows?: number;
}) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return rows.slice(0, maxRows);
    return rows
      .filter((r) =>
        columns.some((c) => String(r[c.key as string] ?? "").toLowerCase().includes(q))
      )
      .slice(0, maxRows);
  }, [rows, columns, query, maxRows]);

  return (
    <div className="space-y-3">
      <div className="relative max-w-xs">
        <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={searchPlaceholder}
          aria-label={searchPlaceholder}
          className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pr-3 pl-9 text-sm text-slate-800 focus:border-cyan-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
        />
      </div>
      <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
          <thead className="bg-slate-50 text-slate-600 dark:bg-slate-800/70 dark:text-slate-300">
            <tr>
              {columns.map((col) => (
                <th key={String(col.key)} className="px-3 py-2.5 font-semibold whitespace-nowrap">
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-slate-900">
            {filtered.map((row, idx) => (
              <tr key={idx} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40">
                {columns.map((col) => (
                  <td key={String(col.key)} className="px-3 py-2 text-slate-700 whitespace-nowrap dark:text-slate-200">
                    {col.render ? col.render(row) : String(row[col.key as string] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
