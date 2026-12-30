-- MySQL least privilege. Change the password and database name.
CREATE USER 'app'@'%' IDENTIFIED BY 'CHANGE_ME';
GRANT SELECT, INSERT, UPDATE, DELETE ON yourdb.* TO 'app'@'%';
