-- =============================================================================
-- seed_data.sql — CineLibrary Sample Data
-- =============================================================================
-- Run AFTER schema.sql to populate the database with realistic test data.
-- All passwords are hashed using Werkzeug's generate_password_hash().
-- Plaintext passwords for testing:
--   admin@cinelibrary.com    -> admin123
--   staff@cinelibrary.com    -> staff123
--   customer accounts        -> customer123
--   studio accounts          -> studio123
-- =============================================================================

USE cinelibrary;

-- =============================================================================
-- PERSONS (real people: customers, staff, admins, contributors, directors)
-- =============================================================================
INSERT INTO persons (full_name, email, phone, date_of_birth, gender) VALUES
-- System users
('Arjun Mehta',      'admin@cinelibrary.com',      '9876543210', '1985-04-12', 'male'),
('Priya Sharma',     'staff@cinelibrary.com',       '9876543211', '1990-08-22', 'female'),
('Rohan Verma',      'rohan@cinelibrary.com',       '9876543212', '1995-03-15', 'male'),
('Sneha Patel',      'sneha@cinelibrary.com',       '9876543213', '1998-07-30', 'female'),
('Karthik Nair',     'karthik@cinelibrary.com',     '9876543214', '1992-11-05', 'male'),
('Aishwarya Rao',    'aishwarya@cinelibrary.com',   '9876543215', '1997-02-18', 'female'),
('Vikram Singh',     'vikram@cinelibrary.com',      '9876543216', '1988-09-25', 'male'),
('Deepa Krishnan',   'deepa@cinelibrary.com',       '9876543217', '1994-06-10', 'female'),
('Rahul Gupta',      'rahul@cinelibrary.com',       '9876543218', '1999-01-20', 'male'),
('Ananya Joshi',     'ananya@cinelibrary.com',      '9876543219', '1996-12-08', 'female'),
-- Studio users
('Srinivas Kumar',   'srinivas@studiomax.com',      '9876543220', '1975-05-14', 'male'),
('Meera Reddy',      'meera@goldenscreen.com',      '9876543221', '1980-03-28', 'female'),
-- Movie contributors (directors/actors — no login needed)
('Christopher Nolan', 'nolan@contributors.com',     NULL,         '1970-07-30', 'male'),
('Rajkumar Hirani',   'hirani@contributors.com',    NULL,         '1962-11-20', 'male'),
('Aamir Khan',        'aamir@contributors.com',      NULL,         '1965-03-14', 'male'),
('Deepika Padukone',  'deepika@contributors.com',   NULL,         '1986-01-05', 'female'),
('Leonardo DiCaprio', 'leo@contributors.com',       NULL,         '1974-11-11', 'male'),
('Natalie Portman',   'natalie@contributors.com',   NULL,         '1981-06-09', 'female'),
('SS Rajamouli',      'rajamouli@contributors.com', NULL,         '1973-10-10', 'male'),
('Ram Charan',        'ramcharan@contributors.com', NULL,         '1985-03-27', 'male'),
('Jr NTR',            'jrntr@contributors.com',     NULL,         '1983-05-20', 'male'),
('Mani Ratnam',       'maniratnam@contributors.com',NULL,         '1956-06-02', 'male'),
('Aishwarya Rai',     'aishrai@contributors.com',   NULL,         '1973-11-01', 'female');

-- =============================================================================
-- USER ACCOUNTS
-- =============================================================================
-- Passwords are Werkzeug pbkdf2:sha256 hashes
-- To generate: from werkzeug.security import generate_password_hash
--              generate_password_hash('admin123')
-- We use pre-generated hashes here for seed data consistency.
INSERT INTO user_accounts (person_id, username, password_hash) VALUES
(1,  'admin',      'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(2,  'staff1',     'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(3,  'rohan_v',    'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(4,  'sneha_p',    'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(5,  'karthik_n',  'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(6,  'aishwarya_r','pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(7,  'vikram_s',   'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(8,  'deepa_k',    'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(9,  'rahul_g',    'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(10, 'ananya_j',   'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(11, 'srinivas_k', 'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
(12, 'meera_r',    'pbkdf2:sha256:600000$aBcDeFgH$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');

-- NOTE: The hash above is a placeholder. The Flask app will regenerate real hashes
-- when users log in or passwords are changed. We'll use a Python script to
-- insert correct hashes after schema creation.

-- =============================================================================
-- ROLES
-- =============================================================================
INSERT INTO account_roles (account_id, role) VALUES
(1, 'admin'),
(2, 'staff'),
(3, 'customer'),
(4, 'customer'),
(5, 'customer'),
(6, 'customer'),
(7, 'customer'),
(8, 'customer'),
(9, 'customer'),
(10,'customer'),
(11,'studio_user'),
(12,'studio_user'),
-- Admin also has customer role (to test multi-role feature)
(1, 'customer');

-- =============================================================================
-- STUDIOS
-- =============================================================================
INSERT INTO studios (studio_name, country, founded_year, website) VALUES
('Warner Bros. Pictures',    'United States', 1923, 'https://www.warnerbros.com'),
('Yash Raj Films',           'India',         1970, 'https://www.yashrajfilms.com'),
('Dharma Productions',       'India',         1976, 'https://www.dharma.co'),
('Arka Media Works',         'India',         2011, 'https://www.arkamediaworks.com'),
('Universal Pictures',       'United States', 1912, 'https://www.universalpictures.com'),
('Madras Talkies',           'India',         1994, NULL),
('Paramount Pictures',       'United States', 1912, 'https://www.paramountpictures.com');

-- =============================================================================
-- FILMS (15+ movies)
-- =============================================================================
INSERT INTO films (title, release_year, runtime_mins, language, genre, synopsis, rating, imdb_score) VALUES
('Inception',             2010, 148, 'English', 'Sci-Fi, Thriller',
 'A thief who steals corporate secrets through the use of dream-sharing technology is given the inverse task of planting an idea into the mind of a C.E.O.',
 'PG-13', 8.8),

('3 Idiots',              2009, 170, 'Hindi', 'Comedy, Drama',
 'Two friends search for their long-lost companion and revisit their college days and triumphs, mishaps and adventures.',
 'PG', 8.4),

('RRR',                   2022, 182, 'Telugu', 'Action, Drama',
 'A fictional story about two Indian revolutionaries, Alluri Sitarama Raju and Komaram Bheem, and their fight against British colonial rule.',
 'NR', 7.9),

('Ponniyin Selvan: I',    2022, 167, 'Tamil', 'Historical, Drama',
 'The story of the early life of Arulmozhi Varman, who later became the great Chola emperor Rajaraja Chola I.',
 'NR', 7.5),

('The Dark Knight',       2008, 152, 'English', 'Action, Crime, Drama',
 'When the menace known as the Joker wreaks havoc and chaos on the people of Gotham, Batman must accept one of the greatest psychological and physical tests.',
 'PG-13', 9.0),

('Lagaan',                2001, 224, 'Hindi', 'Drama, Sport, Musical',
 'In India in 1893, a small village''s residents, struggling with high taxes, bet with the British that they can beat them at cricket.',
 'PG', 8.1),

('Interstellar',          2014, 169, 'English', 'Sci-Fi, Drama',
 'A team of explorers travel through a wormhole in space in an attempt to ensure humanity''s survival.',
 'PG-13', 8.7),

('Dangal',                2016, 161, 'Hindi', 'Biography, Drama, Sport',
 'A former wrestler trains his daughters to become world-class wrestlers despite societal pressure.',
 'NR', 8.4),

('Black Swan',            2010, 108, 'English', 'Drama, Thriller',
 'A committed dancer wins the lead role in a production of Swan Lake but is consumed by obsession.',
 'R', 8.0),

('Baahubali: The Beginning', 2015, 158, 'Telugu', 'Action, Drama, Fantasy',
 'In ancient India, an adventurous and daring man becomes involved in a legend-filled battle of the mighty Baahubali.',
 'NR', 8.0),

('Baahubali 2: The Conclusion', 2017, 167, 'Telugu', 'Action, Drama, Fantasy',
 'When Shiva, the son of Bahubali, learns about his heritage, he begins to question why Kattappa killed his father.',
 'NR', 8.2),

('Guru',                  2007, 167, 'Tamil', 'Biography, Drama',
 'Based on the life of Dhirubhai Ambani, the story follows the rise of a simple man to become a powerful business tycoon.',
 'NR', 7.9),

('Oppenheimer',           2023, 180, 'English', 'Biography, Drama, History',
 'The story of J. Robert Oppenheimer and his role in the development of the atomic bomb during World War II.',
 'R', 8.9),

('PK',                    2014, 153, 'Hindi', 'Comedy, Drama, Sci-Fi',
 'An alien on Earth loses the device he needs to contact his home planet. He tries to find it with the help of a journalist.',
 'PG-13', 8.1),

('Kadal',                 2013, 155, 'Tamil', 'Drama, Romance',
 'A sea-set story about faith, love, and redemption between a fisherman and a young woman.',
 'NR', 6.5),

('Dil Chahta Hai',        2001, 183, 'Hindi', 'Comedy, Drama, Romance',
 'Three inseparable childhood friends are torn apart after a fight but reunite when they help a friend in love.',
 'NR', 8.1),

('Tenet',                 2020, 150, 'English', 'Action, Sci-Fi, Thriller',
 'Armed with only one word, Tenet, and fighting for the survival of the entire world, a secret agent embarks on a journey.',
 'PG-13', 7.4);

-- =============================================================================
-- FILM CREDITS
-- =============================================================================
-- person_id mapping:
--   13=Christopher Nolan, 14=Rajkumar Hirani, 15=Aamir Khan
--   16=Deepika Padukone,  17=Leonardo DiCaprio, 18=Natalie Portman
--   19=SS Rajamouli, 20=Ram Charan, 21=Jr NTR
--   22=Mani Ratnam, 23=Aishwarya Rai
INSERT INTO film_credits (film_id, person_id, credit_role, character_name, billing_order) VALUES
-- Inception (film_id=1)
(1, 13, 'director', NULL, NULL),
(1, 17, 'actor', 'Dom Cobb', 1),

-- 3 Idiots (film_id=2)
(2, 14, 'director', NULL, NULL),
(2, 15, 'actor', 'Rancho', 1),

-- RRR (film_id=3)
(3, 19, 'director', NULL, NULL),
(3, 20, 'actor', 'Alluri Sitarama Raju', 1),
(3, 21, 'actor', 'Komaram Bheem', 2),

-- Ponniyin Selvan (film_id=4)
(4, 22, 'director', NULL, NULL),
(4, 23, 'actor', 'Nandini', 1),
(4, 16, 'actor', 'Ilaiyaraani', 2),

-- The Dark Knight (film_id=5)
(5, 13, 'director', NULL, NULL),

-- Lagaan (film_id=6)
(6, 15, 'actor', 'Bhuvan', 1),

-- Interstellar (film_id=7)
(7, 13, 'director', NULL, NULL),

-- Dangal (film_id=8)
(8, 14, 'director', NULL, NULL),
(8, 15, 'actor', 'Mahavir Singh Phogat', 1),

-- Black Swan (film_id=9)
(9, 18, 'actor', 'Nina Sayers', 1),

-- Baahubali 1 (film_id=10)
(10, 19, 'director', NULL, NULL),

-- Baahubali 2 (film_id=11)
(11, 19, 'director', NULL, NULL),

-- Guru (film_id=12)
(12, 22, 'director', NULL, NULL),
(12, 23, 'actor', 'Meenakshi', 1),

-- Oppenheimer (film_id=13)
(13, 13, 'director', NULL, NULL),

-- PK (film_id=14)
(14, 14, 'director', NULL, NULL),
(14, 15, 'actor', 'PK', 1),

-- Tenet (film_id=17)
(17, 13, 'director', NULL, NULL);

-- =============================================================================
-- STUDIO-FILM ASSOCIATIONS
-- =============================================================================
INSERT INTO studio_films (studio_id, film_id, role) VALUES
(1, 1, 'primary'),   -- WB: Inception
(1, 5, 'primary'),   -- WB: The Dark Knight
(1, 7, 'co_producer'), -- WB: Interstellar (Paramount was primary)
(7, 7, 'primary'),   -- Paramount: Interstellar
(1, 13,'primary'),   -- WB: Oppenheimer
(1, 17,'primary'),   -- WB: Tenet
(2, 2, 'primary'),   -- YRF: 3 Idiots (via distribution)
(3, 2, 'primary'),   -- Dharma: 3 Idiots
(4, 3, 'primary'),   -- Arka: RRR
(4, 10,'primary'),   -- Arka: Baahubali 1
(4, 11,'primary'),   -- Arka: Baahubali 2
(6, 4, 'primary'),   -- Madras Talkies: Ponniyin Selvan
(6, 12,'primary'),   -- Madras Talkies: Guru
(6, 15,'primary'),   -- Madras Talkies: Kadal
(2, 6, 'primary'),   -- YRF: Lagaan
(3, 8, 'primary'),   -- Dharma: Dangal
(2, 16,'primary'),   -- YRF: Dil Chahta Hai
(3, 14,'primary');   -- Dharma: PK

-- =============================================================================
-- STUDIO USERS
-- =============================================================================
INSERT INTO studio_users (account_id, studio_id, can_edit) VALUES
(11, 1, FALSE),   -- srinivas_k -> Warner Bros
(11, 5, FALSE),   -- srinivas_k -> Universal
(12, 2, FALSE),   -- meera_r    -> Yash Raj Films
(12, 6, FALSE);   -- meera_r    -> Madras Talkies

-- =============================================================================
-- MEMBERSHIPS
-- =============================================================================
INSERT INTO memberships (person_id, membership_type, start_date, end_date, status, max_loans_allowed) VALUES
(3,  'premium',  '2026-01-01', '2026-12-31', 'active',    5),
(4,  'standard', '2026-06-01', '2026-11-30', 'active',    3),
(5,  'basic',    '2026-09-01', '2026-10-31', 'expired',   2),  -- expired
(6,  'premium',  '2026-03-15', '2027-03-14', 'active',    5),
(7,  'standard', '2025-10-01', '2026-09-30', 'expired',   3),  -- expired
(8,  'basic',    '2026-10-01', '2026-12-31', 'active',    2),
(9,  'premium',  '2026-05-01', '2027-04-30', 'active',    5),
(10, 'standard', '2026-08-01', '2027-07-31', 'active',    3),
(1,  'premium',  '2026-01-01', '2026-12-31', 'active',    5);   -- admin as customer

-- =============================================================================
-- PHYSICAL COPIES (20+ copies, DVDs and Blu-rays)
-- =============================================================================
-- All copies start as 'available'; the loan INSERT trigger sets them to 'borrowed' automatically.
-- Damaged/retired copies are set via UPDATE after all loans are seeded.
INSERT INTO physical_copies (film_id, barcode, format, copy_status, added_date) VALUES
-- Inception
(1,  'CL-DVD-001', 'DVD',     'available', '2024-01-10'),
(1,  'CL-BRD-001', 'Blu-ray', 'available', '2024-01-10'),
(1,  'CL-BRD-002', 'Blu-ray', 'available', '2024-01-10'),   -- will become 'borrowed' via loan insert
-- 3 Idiots
(2,  'CL-DVD-002', 'DVD',     'available', '2024-02-05'),
(2,  'CL-BRD-003', 'Blu-ray', 'available', '2024-02-05'),
-- RRR
(3,  'CL-BRD-004', 'Blu-ray', 'available', '2024-03-01'),
(3,  'CL-4K-001',  '4K_Blu-ray','available','2024-03-01'),
-- Dark Knight
(5,  'CL-DVD-003', 'DVD',     'available', '2024-01-15'),
(5,  'CL-BRD-005', 'Blu-ray', 'available', '2024-01-15'),   -- will become 'borrowed' via loan insert
-- Interstellar
(7,  'CL-BRD-006', 'Blu-ray', 'available', '2024-04-20'),
(7,  'CL-DVD-004', 'DVD',     'available', '2024-04-20'),   -- will become 'damaged' after loans
-- Dangal
(8,  'CL-DVD-005', 'DVD',     'available', '2024-05-10'),
(8,  'CL-BRD-007', 'Blu-ray', 'available', '2024-05-10'),
-- Baahubali 1
(10, 'CL-BRD-008', 'Blu-ray', 'available', '2024-06-01'),
(10, 'CL-DVD-006', 'DVD',     'available', '2024-06-01'),   -- will become 'borrowed' via loan insert
-- Baahubali 2
(11, 'CL-BRD-009', 'Blu-ray', 'available', '2024-06-01'),
(11, 'CL-DVD-007', 'DVD',     'available', '2024-06-01'),
-- Oppenheimer
(13, 'CL-4K-002',  '4K_Blu-ray','available','2024-08-01'),
(13, 'CL-BRD-010', 'Blu-ray', 'available', '2024-08-01'),
-- PK
(14, 'CL-DVD-008', 'DVD',     'available', '2024-07-15'),
-- Dil Chahta Hai
(16, 'CL-DVD-009', 'DVD',     'available', '2023-01-01'),   -- will become 'retired' after loans
(16, 'CL-BRD-011', 'Blu-ray', 'available', '2024-09-01'),
-- Ponniyin Selvan
(4,  'CL-BRD-012', 'Blu-ray', 'available', '2024-07-01'),
-- Tenet
(17, 'CL-BRD-013', 'Blu-ray', 'available', '2024-10-01');

-- =============================================================================
-- LOANS (active and historical)
-- =============================================================================
-- =============================================================================
-- LOANS — seeding strategy:
-- 1. Drop the BEFORE INSERT trigger temporarily (it blocks seeding)
-- 2. Insert completed (returned) loans first — the AFTER UPDATE trigger 
--    sets copies back to 'available' when returned_at is set.
-- 3. Insert active (unreturned) loans — the AFTER INSERT trigger sets
--    copy_status to 'borrowed'.
-- 4. Re-create the trigger.
-- =============================================================================

DROP TRIGGER IF EXISTS trg_before_loan_insert;
DROP TRIGGER IF EXISTS trg_before_loan_membership_check;

-- Completed loans (returned) — insert first so copies cycle correctly
INSERT INTO loans (copy_id, person_id, checked_out, due_date, returned_at, is_overdue, overdue_fee) VALUES
(1,  3,  '2026-08-15 10:00:00', '2026-08-25', '2026-08-24 14:00:00', FALSE, 0.00),
(3,  9,  '2026-09-01 11:00:00', '2026-09-11', '2026-09-10 16:00:00', FALSE, 0.00),
(2,  8,  '2026-09-15 15:00:00', '2026-09-25', '2026-09-23 12:00:00', FALSE, 0.00),
(4,  9,  '2026-08-01 10:00:00', '2026-08-11', '2026-08-12 09:00:00', TRUE,  1.50),
(5,  10, '2026-07-10 09:00:00', '2026-07-20', '2026-07-22 10:00:00', TRUE,  3.00),
(7,  3,  '2026-10-01 10:00:00', '2026-10-11', '2026-10-11 11:00:00', FALSE, 0.00),
(11, 4,  '2026-09-20 09:00:00', '2026-09-30', '2026-09-29 17:00:00', FALSE, 0.00);

-- Active loans (unreturned) — AFTER INSERT trigger will set copy_status='borrowed'
INSERT INTO loans (copy_id, person_id, checked_out, due_date, returned_at, is_overdue, overdue_fee) VALUES
(3,  3, '2026-10-20 10:00:00', '2026-10-30', NULL, TRUE,  1.50),   -- Rohan, overdue
(9,  4, '2026-10-25 14:30:00', '2026-11-04', NULL, FALSE, 0.00),  -- Sneha, active
(15, 6, '2026-10-28 09:00:00', '2026-11-07', NULL, FALSE, 0.00);  -- Aishwarya, active

-- Recreate the BEFORE INSERT triggers that protect concurrency in production
DELIMITER $$
CREATE TRIGGER trg_before_loan_insert
BEFORE INSERT ON loans
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(20);
    SELECT copy_status INTO v_status
    FROM physical_copies WHERE copy_id = NEW.copy_id;
    IF v_status != 'available' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Cannot borrow: this copy is not available.';
    END IF;
END$$

CREATE TRIGGER trg_before_loan_membership_check
BEFORE INSERT ON loans
FOR EACH ROW
BEGIN
    UPDATE memberships
    SET status = 'expired'
    WHERE person_id = NEW.person_id
      AND status    = 'active'
      AND end_date  < CURDATE();
END$$
DELIMITER ;

-- Set damaged/retired statuses after all loans are seeded
UPDATE physical_copies SET copy_status = 'damaged' WHERE barcode = 'CL-DVD-004';
UPDATE physical_copies SET copy_status = 'retired'  WHERE barcode = 'CL-DVD-009';


-- =============================================================================
-- DIGITAL EDITIONS
-- =============================================================================
INSERT INTO digital_editions (film_id, license_start, license_end, max_concurrent_users, platform_notes) VALUES
(1,  '2024-01-01', '2026-12-31', 10, 'Inception 4K HDR version. Dolby Atmos audio.'),
(2,  '2024-01-01', '2026-12-31', 8,  '3 Idiots — Hindi with subtitles in English and Tamil.'),
(3,  '2024-06-01', '2027-05-31', 15, 'RRR — Available in Telugu, Tamil, Hindi dub.'),
(5,  '2023-06-01', '2026-05-31', 12, 'The Dark Knight — full HD, 5.1 surround.'),
(7,  '2024-01-01', '2027-12-31', 10, 'Interstellar — IMAX enhanced version available.'),
(13, '2024-07-21', '2027-07-20', 20, 'Oppenheimer — IMAX 70mm remaster.'),
(8,  '2024-01-01', '2026-12-31', 5,  'Dangal — Hindi and English dub.'),
(10, '2023-01-01', '2026-12-31', 10, 'Baahubali: The Beginning — All language versions.');

-- =============================================================================
-- DIGITAL ACCESS GRANTS
-- =============================================================================
INSERT INTO digital_access_grants (edition_id, person_id, granted_at, expires_at, is_active) VALUES
(1, 3,  '2026-10-01 08:00:00', '2026-10-31 23:59:59', TRUE),
(1, 9,  '2026-10-15 10:00:00', '2026-11-15 10:00:00', TRUE),
(3, 6,  '2026-10-20 09:00:00', '2026-11-20 09:00:00', TRUE),
(5, 10, '2026-09-01 08:00:00', '2026-09-30 23:59:59', FALSE),  -- expired grant
(7, 4,  '2026-10-25 11:00:00', '2026-11-25 11:00:00', TRUE),
(6, 3,  '2026-10-28 14:00:00', '2026-11-28 14:00:00', TRUE);

-- =============================================================================
-- END OF SEED DATA
-- =============================================================================
-- To verify: SELECT COUNT(*) FROM films;        -- should be 17
--            SELECT COUNT(*) FROM persons;       -- should be 23
--            SELECT COUNT(*) FROM physical_copies; -- should be 24
-- =============================================================================
