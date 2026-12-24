CREATE TABLE facts (
  script VARCHAR, kind VARCHAR, label VARCHAR, weight BIGINT,
  received VARCHAR, bytes BIGINT, first_name VARCHAR
);
-- One 'script' row carries word count and provenance.
-- 'length' rows carry the number of sentences of that length.
-- 'word' and 'start' rows carry each local ranking and its frequency.
