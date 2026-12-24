create extension if not exists vector with schema extensions;
create schema if not exists repomind;
revoke all on schema repomind from public, anon, authenticated;
create table if not exists repomind.projects (
  id text primary key, info jsonb not null
);
create table if not exists repomind.chunks (
  snapshot text not null, id text not null, content text not null,
  meta jsonb not null, embedding extensions.vector(1024) not null,
  primary key(snapshot,id)
);
