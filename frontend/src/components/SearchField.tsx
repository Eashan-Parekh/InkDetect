import { Search } from "lucide-react";

export function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <div className="relative w-full max-w-md">
      <Search size={18} aria-hidden className="absolute top-1/2 left-3 -translate-y-1/2 text-graphite" />
      <input
        type="search"
        aria-label="Search by title or student label"
        placeholder="Title or student label"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-11 w-full rounded-control border border-edge bg-sheet pr-3 pl-10 placeholder:text-graphite hover:border-ink focus-visible:outline-offset-0"
      />
    </div>
  );
}
