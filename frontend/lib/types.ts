export type Country = "uk" | "usa" | "canada" | "australia" | "germany";

export interface StudentProfile {
  name: string | null;
  email: string | null;
  destinations: Country[];
  study_level: string | null;
  field_of_study: string | null;
  budget_usd_per_year: number | null;
  intake: string | null;
  english_test: string | null;
}

export interface LeadAssessment {
  score: number;
  status: "cold" | "warm" | "hot";
  reasons: string[];
  missing: string[];
}

export interface Source {
  id: number;
  title: string;
  file: string;
  score: number;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  intent: "question" | "apply" | "smalltalk" | "off_topic";
  sources: Source[];
  profile: StudentProfile;
  lead: LeadAssessment;
  handed_off: boolean;
  steps: string[];
}

export type StreamEvent =
  | { type: "step"; node: string; label: string }
  | { type: "final"; data: ChatResponse };
