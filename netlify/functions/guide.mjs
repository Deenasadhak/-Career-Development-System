import { createHash } from "node:crypto";
import OpenAI from "openai";

export default async function guide(request) {
  // Only the digest of the random server credential is public.
  const fingerprint = createHash("sha256").update(request.headers.get("x-guide-key") || "").digest("hex");
  if (fingerprint !== "421aff30298532e6659fbcc33894c84156dd0139fe2373b937cc05ac6072b7e3")
    return new Response(null, {status: 403});
  if (request.method !== "POST") return new Response(null, {status: 405});
  const {messages, report} = await request.json();
  if (!Array.isArray(messages) || JSON.stringify(messages).length > 8500)
    return new Response(null, {status: 400});
  try {
    if (!process.env.OPENAI_BASE_URL?.includes("netlify")) return Response.json({error: "gateway unavailable"}, {status: 503});
    const client = new OpenAI({maxRetries: 0, timeout: 16000});
    const result = await client.chat.completions.create({
      model: "gpt-5.4-nano", messages, max_completion_tokens: report ? 500 : 280,
      reasoning_effort: "none", store: false
    });
    const choice = result.choices[0];
    if (!choice?.message.content?.trim() || choice.finish_reason !== "stop")
      return Response.json({error: "incomplete"}, {status: 503});
    return Response.json({text: choice.message.content, model: result.model},
      {headers: {"Cache-Control": "private, no-store"}});
  } catch (error) {
    return Response.json({error: error.status || error.name, reason: String(error.error?.message || error.error?.error?.message || "").slice(0,160)}, {status: 503});
  }
}
