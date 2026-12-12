export type ObligationId = "article-50" | "article-53" | "dora" | "cra";
export declare const OBLIGATION_KEYWORDS: Readonly<Record<ObligationId, readonly string[]>>;
export declare function normalizeEvidenceText(value: unknown): string;
export declare function matchesEvidenceKeyword(text: unknown, keyword: unknown): boolean;
export declare function matchesAnyEvidenceKeyword(text: unknown, keywords: readonly string[]): boolean;
