"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";

export default function SearchBar() {
  const [query, setQuery] = useState("");
  const router = useRouter();

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    router.push(q ? `/?q=${encodeURIComponent(q)}#recent-recipes` : "/#recent-recipes");
  };

  return (
    <form onSubmit={onSubmit} className="hidden items-center lg:flex">
      <div className="relative">
        <Search size={14} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-charcoal-soft" />
        <input
          type="search"
          value={query}
          onChange={(e) => {
            const val = e.target.value;
            setQuery(val);
            router.replace(val.trim() ? `/?q=${encodeURIComponent(val.trim())}#recent-recipes` : "/");
          }}
          placeholder="Search your recipes..."
          aria-label="Search your recipes"
          className="w-56 rounded-full border border-charcoal/15 bg-white py-1.5 pl-9 pr-4 text-sm text-charcoal shadow-sm outline-none transition placeholder:text-charcoal-soft focus:border-terracotta"
        />
      </div>
    </form>
  );
}
