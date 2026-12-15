CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS executors (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    position VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS appeals (
    id INT AUTO_INCREMENT PRIMARY KEY,
    citizen_name VARCHAR(150) NOT NULL,
    contact VARCHAR(100) NOT NULL,
    text TEXT NOT NULL,
    category_id INT NOT NULL,
    executor_id INT NULL,
    status ENUM('Новое', 'В работе', 'Рассмотрено') NOT NULL DEFAULT 'Новое',
    created_date DATE NOT NULL,
    deadline DATE NOT NULL,
    CONSTRAINT fk_appeals_category FOREIGN KEY (category_id) REFERENCES categories (id),
    CONSTRAINT fk_appeals_executor FOREIGN KEY (executor_id) REFERENCES executors (id) ON DELETE SET NULL,
    CONSTRAINT chk_appeals_deadline CHECK (deadline >= created_date)
);
