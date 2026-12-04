import client from "./client";

export const getUserStats = async () => {
    const tz_offset = new Date().getTimezoneOffset();
    const { data } = await client.get("/user/stats", { params: { tz_offset } });
    return data;
};

export const checkHealth = async () => {
    const { data } = await client.get("/health");
    return data;
};
