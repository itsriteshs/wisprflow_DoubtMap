import { expect } from "@playwright/test";

export async function settledAnswer(page, response) {
  expect(response.status()).toBe(202);
  expect((await response.json()).state).toBe("PROCESSING");
  const request = response.request();
  const attempt = request.postDataJSON().attempt_id;
  const headers = { authorization: await request.headerValue("authorization") };
  let receipt;
  await expect.poll(async () => {
    const reply = await page.request.get(response.url().replace(/\/answer$/, `/attempts/${attempt}`), { headers });
    expect(reply.status()).toBe(200);
    receipt = await reply.json();
    return receipt.state;
  }).not.toBe("PROCESSING");
  return receipt;
}
