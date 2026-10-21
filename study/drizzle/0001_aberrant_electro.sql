CREATE TABLE `study_auth_limits` (
	`minute` integer PRIMARY KEY NOT NULL,
	`attempts` integer NOT NULL
);
--> statement-breakpoint
CREATE TABLE `study_controls` (
	`name` text PRIMARY KEY NOT NULL,
	`value` text NOT NULL
);
