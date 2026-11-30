using Avalonia;
using Avalonia.Controls;
using Avalonia.Headless;
using Avalonia.Headless.NUnit;
using Avalonia.Input;
using Avalonia.Input.Raw;
using Avalonia.Threading;
using Avalonia.VisualTree;
using IronPrompt;
using IronPrompt.Services;
using IronPrompt.ViewModels;
using IronPrompt.Views;
using NUnit.Framework;
using System.Text.Json;

[assembly: AvaloniaTestApplication(typeof(DesktopFlow.TestAppBuilder))]

namespace DesktopFlow;
public class TestAppBuilder
{
    public static AppBuilder BuildAvaloniaApp() => AppBuilder.Configure<App>()
        .WithInterFont()
        .UseSkia()
        .UseHeadless(new AvaloniaHeadlessPlatformOptions { UseHeadlessDrawing = false });
}

public class ConversationTests
{
    private static async Task Until(Func<bool> predicate, string message, int seconds = 70)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(seconds));
        while (!predicate())
        {
            try { await Task.Delay(30, timeout.Token); }
            catch (OperationCanceledException) { Assert.Fail(message); }
        }
        Dispatcher.UIThread.RunJobs();
    }

    private static void Capture(MainWindow window, string name)
    {
        var dir = Environment.GetEnvironmentVariable("AH_VISUAL_DIR");
        if (string.IsNullOrWhiteSpace(dir)) return;
        Directory.CreateDirectory(dir);
        Dispatcher.UIThread.RunJobs();
        using var bitmap = window.CaptureRenderedFrame()
            ?? throw new InvalidOperationException("Avalonia produced no rendered frame.");
        bitmap.Save(Path.Combine(dir, name + ".png"));
    }

    [AvaloniaTest]
    public async Task Conversation_through_actual_view_and_runtime()
    {
        var config = HarnessConfiguration.FromEnvironment() ??
            throw new InvalidOperationException("Run through composition E2E driver.");
        var temporary = Path.Combine(Path.GetTempPath(), "agent-harness-ui-e2e-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temporary);
        var settings = Path.Combine(temporary, "window_settings.json");
        string sessionId;
        try
        {
            using (var vm = new MainWindowViewModel(new HarnessChatProvider(config), temporary))
            {
                var window = new MainWindow(settings) { DataContext = vm, Width = 1200, Height = 800 };
                window.Show();
                try
                {
                    await Until(() => vm.SelectedSession is { Id: not "loading" } && vm.Sessions.Count == 1,
                        "Initial conversation did not load.", 10);
                    sessionId = vm.SelectedSession!.Id;
                    var textbox = window.FindControl<TextBox>("PromptTextBox")!;
                    var send = window.FindControl<Button>("SendPromptButton")!;
                    Assert.That(textbox, Is.Not.Null);
                    Assert.That(send, Is.Not.Null);
                    Assert.That(vm.IsAttachmentEnabled, Is.False);
                    Assert.That(vm.CanManageModels, Is.False);

                    async Task Send(string prompt, int expected, string mode)
                    {
                        Assert.That(send.IsEnabled, Is.True);
                        textbox.Focus();
                        window.KeyTextInput(prompt);
                        Assert.That(vm.InputText, Is.EqualTo(prompt), "Input binding");
                        window.KeyPress(Key.Enter, RawInputModifiers.None, PhysicalKey.Enter, "\r");
                        window.KeyRelease(Key.Enter, RawInputModifiers.None, PhysicalKey.Enter, "\r");
                        await Until(() => !vm.IsGenerating && vm.SelectedSession!.Messages.Count == expected,
                            "Turn did not complete: " + vm.HarnessStatus);
                        var answer = vm.SelectedSession!.Messages[^1];
                        Assert.That(answer.GetRawContent(), Is.EqualTo("Integrated"));
                        Assert.That(answer.ExecutionSummary, Does.Contain(mode));
                        await Until(() => window.GetVisualDescendants().OfType<SelectableTextBlock>()
                            .Any(x => x.IsEffectivelyVisible && (x.Text ?? "").Contains(mode)),
                            "Execution summary not bound to visible view.", 10);
                        Assert.That(vm.InputText, Is.Empty);
                    }
                    Capture(window, "01-empty");
                    await Send("Extract: Name must be unique", 2, "fresh");
                    Capture(window, "02-delegation");
                    Assert.That(vm.SelectedSession.Messages[^1].ExecutionSummary, Does.Contain("extract: succeeded"));
                    await Send("Continue.", 4, "native_continuation");
                    Capture(window, "03-continuation");

                    // The real serialized transcript must contain only completed visible turns.
                    var file = Path.Combine(temporary, "Sessions", sessionId + ".json");
                    await Until(() => File.Exists(file), "Session file missing.", 10);
                    using var persisted = JsonDocument.Parse(await File.ReadAllTextAsync(file));
                    var messages = persisted.RootElement.GetProperty("messages");
                    Assert.That(messages.GetArrayLength(), Is.EqualTo(4));
                    Assert.That(messages[1].GetProperty("rawContent").GetString(), Is.EqualTo("Integrated"));
                    Assert.That(messages[3].GetProperty("executionSummary").GetString(), Does.Contain("native_continuation"));
                }
                finally { window.Close(); }
            }

            // Re-open the actual view and verify the stored transcript; SDK-native history
            // is deliberately unavailable after disposing its child process.
            using (var reopened = new MainWindowViewModel(new HarnessChatProvider(config), temporary))
            {
                var window = new MainWindow(settings) { DataContext = reopened, Width = 1200, Height = 800 };
                window.Show();
                try
                {
                    await Until(() => reopened.SelectedSession?.Id == sessionId &&
                        reopened.SelectedSession.Messages.Count == 4, "Saved conversation not restored.", 10);
                    var textbox = window.FindControl<TextBox>("PromptTextBox")!;
                    textbox.Focus();
                    window.KeyTextInput("After restart.");
                    Assert.That(reopened.InputText, Is.EqualTo("After restart."));
                    window.KeyPress(Key.Enter, RawInputModifiers.None, PhysicalKey.Enter, "\r");
                    window.KeyRelease(Key.Enter, RawInputModifiers.None, PhysicalKey.Enter, "\r");
                    await Until(() => !reopened.IsGenerating && reopened.SelectedSession!.Messages.Count == 6,
                        "Reopened turn did not complete: " + reopened.HarnessStatus);
                    Assert.That(reopened.SelectedSession!.Messages[^1].GetRawContent(), Is.EqualTo("Integrated"));
                    Assert.That(reopened.SelectedSession.Messages[^1].ExecutionSummary, Does.Contain("visible_projection"));
                    Capture(window, "04-reopened");
                }
                finally { window.Close(); }
            }
        }
        finally
        {
            // A unique test directory; never touch existing user data.
            try { Directory.Delete(temporary, recursive: true); } catch (IOException) { }
        }
    }
}
