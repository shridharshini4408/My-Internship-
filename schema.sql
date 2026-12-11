CREATE DATABASE IF NOT EXISTS flask_login
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE flask_login;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL
);
