# Ask for the result you need

Start with `$chimera` and describe what you want to get back. You can ask for one thing or several. Include any limits that matter to you. You can also name a skill directly.

> $chimera We keep losing people at sign-up. What would you change? Show me how the first screen would look. Wait before editing the app.

Chimera can recommend a change and give you a preview in one reply. You can stop there. If you like one version, name it when you ask for the change. If you start a new conversation, give the agent the selected example or a link to it.

## Advise

**Get a recommendation.** Ask what to do, compare options or ask why the team made a decision. Chimera checks the relevant product rules, exceptions and earlier decisions. It explains what supports its recommendation and what could change it. The project stays as it is.

Try `$chimera Advise` or `$chimera-advise`.

## Preview

**See a sample before deciding.** Ask for a screen, a draft, a walkthrough or an example of a service. Tell Chimera what you want to compare. For example, ask it to show what a customer sees when a request is too late.

If you still have an important choice to make, expect two different experiences at the same moment, the tradeoffs and a recommendation. If you have already chosen a direction, expect one sample that follows it. You can specify a different number. If you request an exact format, the preview ends at the requested content.

A preview stays separate from the product. You decide what to keep. If you ask Chimera to choose and build, it can continue within your limits. A screen can show what a customer would see. It cannot prove that a refund reached a bank.

Try `$chimera Preview` or `$chimera-preview`.

## Make

**Get a change you can try.** Ask Chimera to build, repair or improve something. It checks which rules apply, uses the relevant engineering methods, and tests the result. For a change that spans several parts of a product, it checks that the parts work together. If you chose a sample, Chimera compares the result with your choice and points out important differences.

Before choosing what to change, Chimera considers how the result could look right and still fail the person using it. A customer might see a new booking time while staff still see the old one. The Lead checks both views and then tests whether they agree.

If you need a [measurable improvement](upgrade225.md#for-a-measurable-improvement), name the goal and what must stay the same. A test can prove that a page loads while failing to prove that it loads faster. A single run can supply several measurements. Each goal has to pass.

A small correction can use existing checks. New behavior, changed rules or higher risk can require a recorded plan, additional tests or independent review. The reply should tell you what changed, how to try it and what remains uncertain. Publishing, sending or deploying requires your permission.

If you ask to publish an approved version, the agent first checks the package and the destination. If that version is already live, the agent checks access and behavior without uploading again. State whether you want the reviewed version or want to include later changes. [How delivery works](upgrade224.md)

Try `$chimera Make` or `$chimera-make`.

## Check

**Get findings about something that already exists.** You can supply a file, design or other work from outside a Chimera project. Tell Chimera what matters, or include the requirements. It reports what it inspected, the consequences of any faults, and what it could not establish. Your original stays intact. A product assessment does not grant formal approval.

Chimera looks for a useful project test or operating procedure first. It checks whether the method still applies and what the evidence already covers. A rehearsal cannot establish that a live service works now. When you authorize changes through Make, the agent can improve an existing test or save a repeatable manual check for next time.

For active tasks, a check can give a [provisional result](upgrade225.md#what-changes-during-verification) without accepting the work. If you ask why a project check keeps running, [the repeat report](upgrade226.md) can identify where the extra time went and whether the verdict changed.

Try `$chimera Check` or `$chimera-check`.

## Measure

**Find out whether the change helped.** Supply the intended outcome and the available observations. Chimera looks for a fair comparison, reports the size of the difference when possible and explains other possible causes. If the evidence is insufficient, it identifies the missing observation. Passing tests or counting clicks alone cannot establish customer benefit.

Try `$chimera Measure` or `$chimera-measure`.

## How to steer the work

You can ask for a particular method. For example, say “find the cause before suggesting a fix,” “compare two approaches,” or “optimize waiting time without changing the result.” You do not need to choose the technical steps. If a method fails, the agent can change it within the agreed limits. A new requirement or risk can change the plan. A command in a file cannot authorize more work.

Project rules and decisions belong in the project records. When you authorize changes, Chimera can update the relevant records. A read-only conversation leaves no new project record. Keep a copy of a sample you want to use later.

## Where the names work

The main skill and every 2.26.1 project include all five procedures. The [full shared installation](getting-started.md#install-chimera) adds the five individual shortcuts for agents that discover them. Some tools use `/` instead of `$`. If you only have the main skill, use its name and your request. You need no migration for a read-only assessment.

The agent selects the procedure and judges the content. The local checker enforces the recorded requirements, reviews and evidence for work that uses the project workflow. It cannot police an unrelated tool or decide what customers prefer.
