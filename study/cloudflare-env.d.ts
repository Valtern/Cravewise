declare namespace Cloudflare {
  interface Env {
    DB?: D1Database;
    BUCKET?: R2Bucket;
    STUDY_ADMIN_KEY?: string;
    STUDY_WORKER_KEY?: string;
  }
}
