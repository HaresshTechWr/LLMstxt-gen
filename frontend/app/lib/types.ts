export type Status = "idle" | "detecting" | "fetching" | "building" | "done" | "error";
export type OutputTab = "llms_txt" | "llms_full_txt";

export interface GenerateRequest {
  url: string;
  site_name?: string;
  site_description?: string;
}

export interface GenerateResponse {
  site_name: string;
  site_url: string;
  source: string;
  total_pages: number;
  llms_txt: string;
  llms_full_txt: string;
}
