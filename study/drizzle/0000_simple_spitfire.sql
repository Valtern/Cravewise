CREATE TABLE `study_access_keys` (
	`id` text PRIMARY KEY NOT NULL,
	`hash` text NOT NULL,
	`prefix` text NOT NULL,
	`label` text NOT NULL,
	`created` text NOT NULL,
	`revoked` text,
	`uses` integer DEFAULT 0 NOT NULL,
	`last_used` text
);
--> statement-breakpoint
CREATE UNIQUE INDEX `study_key_hash` ON `study_access_keys` (`hash`);--> statement-breakpoint
CREATE TABLE `study_arms` (
	`id` text PRIMARY KEY NOT NULL,
	`search_id` text NOT NULL,
	`position` integer NOT NULL,
	`system` text NOT NULL,
	`ranking` text NOT NULL,
	`metadata` text DEFAULT '{}' NOT NULL,
	`delivered` text DEFAULT '[]' NOT NULL,
	`details` text DEFAULT '[]' NOT NULL,
	`selected_id` integer,
	`selected_rank` integer,
	`outcome` text,
	`notes` text,
	`submitted` text,
	FOREIGN KEY (`search_id`) REFERENCES `study_searches`(`id`) ON UPDATE no action ON DELETE cascade
);
--> statement-breakpoint
CREATE UNIQUE INDEX `study_arm_position` ON `study_arms` (`search_id`,`position`);--> statement-breakpoint
CREATE TABLE `study_judgments` (
	`arm_id` text NOT NULL,
	`recipe_id` integer NOT NULL,
	`rank` integer NOT NULL,
	`grade` text NOT NULL,
	`notes` text DEFAULT '' NOT NULL,
	`updated` text NOT NULL,
	PRIMARY KEY(`arm_id`, `recipe_id`),
	FOREIGN KEY (`arm_id`) REFERENCES `study_arms`(`id`) ON UPDATE no action ON DELETE cascade
);
--> statement-breakpoint
CREATE TABLE `study_participants` (
	`id` text PRIMARY KEY NOT NULL,
	`key_id` text NOT NULL,
	`created` text NOT NULL,
	`consent_version` text NOT NULL,
	`training_consent` integer DEFAULT 0 NOT NULL,
	`first_order` integer NOT NULL,
	`preferences` text DEFAULT '{}' NOT NULL,
	FOREIGN KEY (`key_id`) REFERENCES `study_access_keys`(`id`) ON UPDATE no action ON DELETE no action
);
--> statement-breakpoint
CREATE UNIQUE INDEX `study_participant_key` ON `study_participants` (`key_id`);--> statement-breakpoint
CREATE TABLE `study_recipe_chunks` (
	`search_id` text NOT NULL,
	`chunk` integer NOT NULL,
	`documents` text NOT NULL,
	PRIMARY KEY(`search_id`, `chunk`),
	FOREIGN KEY (`search_id`) REFERENCES `study_searches`(`id`) ON UPDATE no action ON DELETE cascade
);
--> statement-breakpoint
CREATE TABLE `study_searches` (
	`id` text PRIMARY KEY NOT NULL,
	`participant_id` text NOT NULL,
	`request_id` text NOT NULL,
	`created` text NOT NULL,
	`craving` text NOT NULL,
	`preferences` text NOT NULL,
	`ordinal` integer NOT NULL,
	`state` text NOT NULL,
	`status` text,
	`metadata` text DEFAULT '{}' NOT NULL,
	`job` text,
	`error` text,
	`overall_notes` text,
	`completed` text,
	FOREIGN KEY (`participant_id`) REFERENCES `study_participants`(`id`) ON UPDATE no action ON DELETE cascade
);
--> statement-breakpoint
CREATE UNIQUE INDEX `study_request_identity` ON `study_searches` (`participant_id`,`request_id`);--> statement-breakpoint
CREATE INDEX `study_participant_searches` ON `study_searches` (`participant_id`);--> statement-breakpoint
CREATE TABLE `study_sessions` (
	`hash` text PRIMARY KEY NOT NULL,
	`key_id` text NOT NULL,
	`created` integer NOT NULL,
	`touched` integer NOT NULL,
	`expires` integer NOT NULL,
	FOREIGN KEY (`key_id`) REFERENCES `study_access_keys`(`id`) ON UPDATE no action ON DELETE no action
);
--> statement-breakpoint
CREATE TABLE `study_withdrawals` (
	`participant_id` text PRIMARY KEY NOT NULL,
	`at` text NOT NULL,
	`reason` text DEFAULT 'participant_withdrawal' NOT NULL
);
