using Aspire.Hosting;
using Aspire.Hosting.ApplicationModel;

// Development orchestration only. The published desktop executable does not
// reference Aspire; its private stdio bridge remains owned by the client.
static string Required(string name) => Environment.GetEnvironmentVariable(name)
    ?? throw new InvalidOperationException($"Missing composition variable: {name}");
static string Value(string name, string fallback) => Environment.GetEnvironmentVariable(name) ?? fallback;

var root = Path.GetFullPath(Required("AH_COMPOSITION_ROOT"));
var runtime = Path.Combine(root, "runtime");
var ui = Path.Combine(root, "ui");
var principal = Required("AH_PRINCIPAL");
var research = Required("AH_RESEARCH");
var extract = Required("AH_EXTRACT");
var endpoint = Value("AH_ENDPOINT", "http://127.0.0.1:11434/v1");
var e2e = Value("AH_MODE", "desktop") == "e2e";
if (!File.Exists(Path.Combine(runtime, "agent_harness", "chat_bridge.py")) ||
    !File.Exists(Path.Combine(ui, "IronPrompt", "IronPrompt.csproj")))
    throw new InvalidOperationException("Initialize the pinned submodules first.");
if (!OperatingSystem.IsWindows())
    throw new PlatformNotSupportedException("The first composition target is Windows x64.");
// No dashboard or external listener needed. No Docker/containers.
var builder = DistributedApplication.CreateBuilder(new DistributedApplicationOptions
{
    Args = args, DisableDashboard = true, EnableResourceLogging = true,
    TrustDeveloperCertificate = false, DeveloperCertificateDefaultHttpsTerminationEnabled = false
});
var doctor = builder.AddExecutable("runtime-doctor", "pwsh", runtime,
    "-NoProfile", "-NonInteractive", "-File", Path.Combine(runtime, "scripts", "harness.ps1"),
    "-Action", "Doctor", "-Endpoint", endpoint, "-Principal", principal, "-Research", research, "-Extract", extract);

IResourceBuilder<ExecutableResource> ConfigureChat(IResourceBuilder<ExecutableResource> resource) =>
    resource.WithEnvironment("IRONPROMPT_HARNESS_ROOT", runtime)
        .WithEnvironment("IRONPROMPT_HARNESS_ENDPOINT", endpoint)
        .WithEnvironment("IRONPROMPT_HARNESS_PRINCIPAL", principal)
        .WithEnvironment("IRONPROMPT_HARNESS_RESEARCH", research)
        .WithEnvironment("IRONPROMPT_HARNESS_EXTRACT", extract)
        .WithEnvironment("IRONPROMPT_HARNESS_SECONDS", Value("AH_SECONDS", "180"))
        .WithEnvironment("IRONPROMPT_HARNESS_REQUESTS", Value("AH_REQUESTS", "16"))
        .WithEnvironment("IRONPROMPT_HARNESS_TOKENS", Value("AH_TOKENS", "16000"))
        .WithEnvironment("IRONPROMPT_HARNESS_DELEGATIONS", Value("AH_DELEGATIONS", "4"))
        .WithEnvironment("IRONPROMPT_HARNESS_CAPTURE", Value("AH_CAPTURE", "operational"));

if (!e2e)
{
    var dir = Path.Combine(root, "artifacts", "chat");
    var exe = Path.Combine(dir, "IronPrompt.exe");
    if (!File.Exists(exe)) throw new FileNotFoundException("Publish NativeAOT first.", exe);
    ConfigureChat(builder.AddExecutable("chat", exe, dir)).WaitForCompletion(doctor);
    await using var desktop = builder.Build();
    await desktop.RunAsync();
    return 0;
}

// The scripted provider is started by the test driver and bound to an ephemeral loopback port.
// Test both the actual NativeAOT provider process and actual Avalonia views, sequentially.
var smokeDir = Path.Combine(root, "artifacts", "provider-smoke");
var smoke = builder.AddExecutable("native-e2e", Path.Combine(smokeDir, "ProviderSmoke.exe"), smokeDir,
    "--real-bridge", runtime, endpoint).WaitForCompletion(doctor);
var viewTest = ConfigureChat(builder.AddExecutable("ui-e2e", "dotnet", root,
    "test", Path.Combine(root, "tests", "DesktopFlow", "DesktopFlow.csproj"),
    "-c", "Release", "--no-build", "--no-restore", "--logger", "console;verbosity=normal"))
    .WithEnvironment("AH_VISUAL_DIR", Value("AH_VISUAL_DIR", ""))
    .WaitForCompletion(smoke);

await using var app = builder.Build();
using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(5));
try
{
    await app.StartAsync(timeout.Token);
    async Task<bool> Completed(string name)
    {
        var result = await app.ResourceNotifications.WaitForResourceAsync(name, e =>
            e.Snapshot.State?.Text == KnownResourceStates.FailedToStart ||
            (e.Snapshot.State?.Text is { } state && KnownResourceStates.TerminalStates.Contains(state) &&
                e.Snapshot.ExitCode is not null), timeout.Token);
        Console.WriteLine($"COMPOSITION_RESOURCE {name} state={result.Snapshot.State?.Text} exit={result.Snapshot.ExitCode}");
        return result.Snapshot.ExitCode == 0;
    }
    if (!await Completed(doctor.Resource.Name))
    {
        Console.Error.WriteLine("COMPOSITION_PREFLIGHT_FAILED");
        return 2;
    }
    if (!await Completed(smoke.Resource.Name) || !await Completed(viewTest.Resource.Name))
        return 3;
    Console.WriteLine("COMPOSITION_E2E_PASSED");
    return 0;
}
finally
{
    using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(20));
    await app.StopAsync(stop.Token);
}
