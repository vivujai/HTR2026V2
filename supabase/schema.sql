-- GreenQuest schema. Run in the Supabase SQL editor.
-- The FastAPI backend talks to these tables with the service-role key, so RLS stays on with no public policies.

create extension if not exists "pgcrypto";

create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  email text unique not null,
  password_hash text not null,
  name text,                       -- display name shown to friends (falls back to the email's first part)
  created_at timestamptz not null default now()
);

create table if not exists profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  survey jsonb not null,
  footprint jsonb not null,        -- annual kg CO2 per category + total
  tier text not null,              -- Beginner / Intermediate / Expert
  opportunities jsonb not null,    -- top 3 categories
  created_at timestamptz not null default now()
);

create table if not exists missions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  title text not null,
  description text not null,
  category text not null,
  difficulty text not null default 'easy',
  xp int not null,
  co2_kg numeric not null,
  money_saved numeric not null default 0,
  status text not null default 'active', -- active / completed
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

-- The XP ledger. Stats are recomputed from this on every read.
create table if not exists activities (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  kind text not null,              -- mission / log / receipt / commitment / shopping
  text text not null,
  category text not null default 'other',
  xp int not null default 0,
  co2_kg numeric not null default 0,
  money_saved numeric not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists receipts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  store text,
  purchase_date text,
  items jsonb not null,
  total_co2_kg numeric not null,
  created_at timestamptz not null default now()
);

create table if not exists commitments (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  receipt_id uuid references receipts(id) on delete set null,
  item text not null,
  alternative text not null,
  co2_saved_kg numeric not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists friendships (
  id uuid primary key default gen_random_uuid(),
  requester_id uuid not null references users(id) on delete cascade,
  addressee_email text not null,   -- lowercased email typed by the requester; may not have an account yet
  addressee_id uuid references users(id) on delete cascade,  -- set when accepted
  status text not null default 'pending', -- pending / accepted
  created_at timestamptz not null default now(),
  unique (requester_id, addressee_email)
);
create index if not exists friendships_addressee_email_idx on friendships (addressee_email);

alter table users enable row level security;
alter table profiles enable row level security;
alter table missions enable row level security;
alter table activities enable row level security;
alter table receipts enable row level security;
alter table commitments enable row level security;
alter table friendships enable row level security;

-- Newer Supabase projects don't auto-grant table access to the API roles.
-- The backend uses the service_role key only; anon/authenticated get nothing.
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
