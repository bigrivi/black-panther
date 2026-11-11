-- Add business fields to the operation log table: business description,
-- operation type and business object identifier.
-- For a fresh database just import backend/data.sql; this file is only needed
-- for existing databases.
ALTER TABLE `sys_operation_log`
  ADD COLUMN `operation_desc` varchar(255) DEFAULT NULL
    COMMENT 'Business description, e.g. create user; distinct from title (endpoint description)' AFTER `device`,
  ADD COLUMN `operation_type` tinyint(4) DEFAULT NULL
    COMMENT 'Operation type: 1 create / 2 update / 3 delete / 4 login / 5 logout / 6 export / 99 other' AFTER `operation_desc`,
  ADD COLUMN `target` varchar(255) DEFAULT NULL
    COMMENT 'Business object identifier; see args for the full payload' AFTER `operation_type`;
