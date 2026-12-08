import client from "./client";

export const getInterviewHistory = async () => {
    const { data } = await client.get("/interview/history");
    return data;
};

export const deleteInterview = async (sessionId: string) => {
    const { data } = await client.delete(`/interview/${sessionId}`);
    return data;
};

export const getInterviewDetails = async (sessionId: string) => {
    const { data } = await client.get(`/interview/${sessionId}`);
    return data;
};

export interface InterviewTranscribeResponse {
    text: string;
    provider: string;
    model: string;
    duration_ms: number;
    remaining_daily_clips?: number | null;
}

export const transcribeInterviewAudio = async (
    audioBlob: Blob,
    extension: string,
    options?: { role?: string; company?: string; signal?: AbortSignal }
): Promise<InterviewTranscribeResponse> => {
    const form = new FormData();
    form.append("file", audioBlob, `interview_answer.${extension}`);
    if (options?.role) {
        form.append("role", options.role);
    }
    if (options?.company) {
        form.append("company", options.company);
    }
    const { data } = await client.post("/interview/transcribe", form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 30_000,
        signal: options?.signal,
    });
    return data as InterviewTranscribeResponse;
};
