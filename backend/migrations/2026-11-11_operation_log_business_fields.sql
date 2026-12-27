-- Historical, pre-Alembic migration: adds business fields to the operation log.
-- Kept only for databases created before Alembic was introduced; the initial
-- Alembic revision already contains these columns, so new databases do not need
-- this file. Run `alembic upgrade head` instead.
ALTER TABLE `sys_operation_log`
  ADD COLUMN `operation_desc` varchar(255) DEFAULT NULL
    COMMENT 'Business description, e.g. create user; distinct from title (endpoint description)' AFTER `device`,
  ADD COLUMN `operation_type` tinyint(4) DEFAULT NULL
    COMMENT 'Operation type: 1 create / 2 update / 3 delete / 4 login / 5 logout / 6 export / 99 other' AFTER `operation_desc`,
  ADD COLUMN `target` varchar(255) DEFAULT NULL
    COMMENT 'Business object identifier; see args for the full payload' AFTER `operation_type`;
