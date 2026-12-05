-- Friends: request by email, accept to share profile, email, name and score.
-- Safe to run more than once.

alter table users add column if not exists name text;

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

alter table friendships enable row level security;
grant all on table friendships to service_role;
