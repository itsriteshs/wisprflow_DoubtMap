# Phase 11 — Product recovery and verification

The implementation keeps the existing classroom loop and adds persisted response processing, clearer evidence reporting, local recording review, and teacher-approved custom content. [Audit and acceptance results](../docs/PHASE11_AUDIT.md)

## Local workflows

1. Start with `docker compose up -d --build --wait` and open [DoubtMap](http://localhost:3000). Default startup supports both curated topics with typed commands and answers.
2. In the teacher workspace, use **Test microphone** to record and listen locally. For a voice instruction, confirm the recognized words before applying changes. Try “Check slow start and congestion avoidance for two minutes for 23 students,” then “Make it three minutes.” Check the title, objectives, prerequisite graph, bank and room size. Preview, create the lobby, share its QR/link and start the timer explicitly.
3. Join in two independent browser contexts. Submit a supported explanation and a misconception with its neutral probe. Confirm the class counts and teaching plan, close the round, inspect the private recaps, then open the alternate follow-up check.
4. With a configured topic generator, submit non-sensitive course notes in **Draft a custom topic**. Review the proposed concepts, edges, questions, rubric and remediation. Save any edits and approve the latest version when creating the lobby.
5. Under a provider outage, use curated topics and basic checking. Accepted classroom responses show a processing receipt and a clear terminal failure if checking is unavailable. Use the teaching plan and comparison with the evidence that actually arrived.

## Release controls

Run the standard backend, frontend, E2E and Compose checks, then the physical device walkthrough. Socialize the exact approved revision and rollback point before any deployment. The migration head is `0008_reflections`. [Test and deployment procedures](../docs/TEST_RELEASE.md)

The app uses English canonical questions for generated topics and Newton. TCP has reviewed English, Hindi, Tamil, Hinglish and Tanglish variants. Generated lessons use a structured content editor and teacher approval. Reflections use conservative curated evidence rules and have their own aggregate counts. Browser audio verification, synthesized provider inputs and authentic microphone tests have different acceptance criteria.
