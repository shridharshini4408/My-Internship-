CREATE DATABASE IF NOT EXISTS beauty_parlour
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE beauty_parlour;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS admin (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS services (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    description TEXT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    duration_minutes SMALLINT UNSIGNED NOT NULL,
    image_url VARCHAR(500) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS appointments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    service_id INT NOT NULL,
    appointment_date DATE NOT NULL,
    time_slot TIME NOT NULL,
    customer_name VARCHAR(120) NOT NULL,
    customer_phone VARCHAR(30) NOT NULL,
    notes VARCHAR(1000) NULL,
    status ENUM('pending', 'approved', 'rejected', 'cancelled', 'completed')
        NOT NULL DEFAULT 'pending',
    active_slot VARCHAR(40)
        GENERATED ALWAYS AS (
            CASE
                WHEN status IN ('pending', 'approved')
                THEN CONCAT(appointment_date, ' ', time_slot)
                ELSE NULL
            END
        ) STORED,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_appointments_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT fk_appointments_service
        FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT,
    CONSTRAINT uq_appointments_active_slot UNIQUE (active_slot),
    INDEX idx_appointments_user_date (user_id, appointment_date),
    INDEX idx_appointments_status_date (status, appointment_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS feedback (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    rating TINYINT UNSIGNED NOT NULL,
    comment VARCHAR(1000) NOT NULL,
    status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_feedback_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT chk_feedback_rating CHECK (rating BETWEEN 1 AND 5),
    INDEX idx_feedback_status_created (status, created_at)
) ENGINE=InnoDB;

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Signature Facial', 'A restorative cleanse, gentle exfoliation and nourishing mask for a fresh, luminous complexion.', 65.00, 60,
       'https://images.unsplash.com/photo-1570172619644-dfd03ed5d881?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Signature Facial');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Precision Haircut', 'A personalised cut and finish shaped to your style, hair texture and everyday routine.', 48.00, 45,
       'https://images.unsplash.com/photo-1562322140-8baeececf3df?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Precision Haircut');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Nourishing Hair Spa', 'A deeply conditioning scalp ritual with a relaxing massage and polished blow-dry.', 72.00, 75,
       'https://images.unsplash.com/photo-1519699047748-de8e457a634e?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Nourishing Hair Spa');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Bridal Makeup', 'Camera-ready bridal artistry, tailored to your look and finished with lasting products.', 220.00, 120,
       'https://images.unsplash.com/photo-1487412947147-5cebf100ffc2?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Bridal Makeup');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Classic Manicure', 'Shape, cuticle care and a flawless polish for beautifully finished hands.', 35.00, 40,
       'https://images.unsplash.com/photo-1604654894610-df63bc536371?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Classic Manicure');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Relaxing Pedicure', 'A soothing soak, expert nail care and softening treatment with your choice of polish.', 42.00, 50,
       'https://images.unsplash.com/photo-1519014816548-bf5fe059798b?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Relaxing Pedicure');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Smooth Waxing', 'Comfortable, professional hair removal using skin-conscious products and technique.', 30.00, 30,
       'https://images.unsplash.com/photo-1596755389378-c31d21fd1273?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Smooth Waxing');

INSERT INTO services (name, description, price, duration_minutes, image_url)
SELECT 'Brow Threading', 'Precise brow shaping that enhances your natural features with a clean, defined finish.', 18.00, 20,
       'https://images.unsplash.com/photo-1512496015851-a90fb38ba796?auto=format&fit=crop&w=900&q=85'
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Brow Threading');
