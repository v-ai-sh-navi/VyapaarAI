create extension if not exists pgcrypto;

create table if not exists public.products (
 id uuid primary key default gen_random_uuid(), merchant_id uuid not null references auth.users(id) on delete cascade,
 name text not null, sku text, unit text not null default 'piece', selling_price numeric(12,2) not null default 0 check(selling_price>=0),
 stock_qty numeric(12,3) not null default 0 check(stock_qty>=0), low_stock_threshold numeric(12,3) not null default 5,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists public.customers (
 id uuid primary key default gen_random_uuid(), merchant_id uuid not null references auth.users(id) on delete cascade,
 name text not null, phone text, outstanding_balance numeric(12,2) not null default 0, created_at timestamptz not null default now()
);
create table if not exists public.bills (
 id uuid primary key default gen_random_uuid(), merchant_id uuid not null references auth.users(id) on delete cascade,
 invoice_number text not null, customer_id uuid, customer_name text, total_amount numeric(12,2) not null,
 amount_received numeric(12,2) not null default 0, pending_amount numeric(12,2) not null default 0,
 payment_status text not null default 'draft' check(payment_status in ('paid','partial','needs_review','draft')),
 pending_reason text not null default 'none' check(pending_reason in ('udhaar','unresolved','none')),
 notes text, created_at timestamptz not null default now()
);
create table if not exists public.bill_items (
 id uuid primary key default gen_random_uuid(), merchant_id uuid not null references auth.users(id) on delete cascade,
 bill_id uuid not null references public.bills(id) on delete cascade, product_id uuid, product_name text not null,
 quantity numeric(12,3) not null, unit text not null default 'piece', unit_price numeric(12,2) not null, subtotal numeric(12,2) not null
);
create table if not exists public.payment_records (
 id uuid primary key default gen_random_uuid(), merchant_id uuid not null references auth.users(id) on delete cascade,
 bill_id uuid references public.bills(id) on delete set null, amount numeric(12,2) not null check(amount>0),
 method text not null check(method in ('cash','upi','card')), reference text, source text not null default 'merchant_entered',
 match_status text not null default 'matched' check(match_status in ('matched','unmatched','review','duplicate')),
 created_at timestamptz not null default now()
);
create index if not exists idx_products_merchant on public.products(merchant_id);
create index if not exists idx_customers_merchant on public.customers(merchant_id);
create index if not exists idx_bills_merchant_date on public.bills(merchant_id,created_at desc);
create index if not exists idx_payments_merchant on public.payment_records(merchant_id,created_at desc);

-- RLS protects direct authenticated-client access. Backend uses service role only after verifying the user's JWT.
alter table public.products enable row level security;
alter table public.customers enable row level security;
alter table public.bills enable row level security;
alter table public.bill_items enable row level security;
alter table public.payment_records enable row level security;
do $$ declare t text; begin
 foreach t in array array['products','customers','bills','bill_items','payment_records'] loop
  execute format('drop policy if exists merchant_owns_rows on public.%I',t);
  execute format('create policy merchant_owns_rows on public.%I for all to authenticated using (merchant_id = auth.uid()) with check (merchant_id = auth.uid())',t);
 end loop;
end $$;
