-- VyapaarAI V2 assistant migration. Run after schema.sql in Supabase SQL editor.
create table if not exists public.assistant_actions (
 id uuid primary key default gen_random_uuid(),
 action_id uuid not null unique,
 merchant_id uuid not null references auth.users(id) on delete cascade,
 status text not null default 'pending' check(status in ('pending','confirmed','cancelled')),
 tool_name text not null,
 arguments jsonb not null default '{}'::jsonb,
 request_text text not null,
 preview jsonb not null default '{}'::jsonb,
 result jsonb,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create index if not exists idx_assistant_actions_merchant on public.assistant_actions(merchant_id,created_at desc);
alter table public.assistant_actions enable row level security;
drop policy if exists assistant_actions_merchant_all on public.assistant_actions;
create policy assistant_actions_merchant_all on public.assistant_actions
 for all using (auth.uid()=merchant_id) with check (auth.uid()=merchant_id);

-- Append-only Khata ledger. Balance remains mirrored on customers for existing screens.
create table if not exists public.khata_entries (
 id uuid primary key default gen_random_uuid(),
 merchant_id uuid not null references auth.users(id) on delete cascade,
 customer_id uuid references public.customers(id) on delete set null,
 customer_name text not null,
 entry_type text not null check(entry_type in ('credit','payment','adjustment')),
 amount numeric(12,2) not null check(amount>0),
 description text,
 created_at timestamptz not null default now()
);
create index if not exists idx_khata_entries_merchant_customer on public.khata_entries(merchant_id,customer_id,created_at desc);
alter table public.khata_entries enable row level security;
drop policy if exists khata_entries_merchant_all on public.khata_entries;
create policy khata_entries_merchant_all on public.khata_entries
 for all using (auth.uid()=merchant_id) with check (auth.uid()=merchant_id);

-- Embedding storage is optional; application search uses semantic embeddings plus BM25.
-- pgvector can be enabled later for persistent vector retrieval at larger scale.
