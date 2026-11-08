"""Deep, original AlphaX lesson documents for the C learning path.

The public course renderer consumes these blocks as headings, prose, code,
checklists and labs.  Keeping the material separate from the catalogue seed
makes it easier for an administrator to review or replace a complete lesson.
"""


C_DEEP_LESSON_BLOCKS = {
    "Setting Up the Development Environment": (
        {
            "title": "What a C development environment contains",
            "paragraphs": (
                "A development environment is the workspace used to write, compile, run and debug programs. A beginner setup needs a source-code editor, a standards-aware C compiler, a terminal and a debugger. Each tool has a separate job, so learning the workflow is more useful than depending on one particular IDE.",
                "The editor stores human-readable .c files. The compiler translates and checks them. The terminal runs build commands and executables. The debugger pauses a running program so values and control flow can be inspected.",
            ),
            "points": (
                "Editor: VS Code, code-server, nano or vim.",
                "Compiler: GCC or Clang with warnings enabled.",
                "Terminal: manages files and runs repeatable commands.",
                "Debugger: GDB or an IDE debugger for evidence-based diagnosis.",
            ),
        },
        {
            "title": "Create a clean course workspace",
            "paragraphs": ("Keep course files separate from personal and production data. One folder per lesson makes commands reproducible and prevents an old executable from being confused with newly edited source.",),
            "code": "mkdir -p ~/alphax-c-course/01-environment\ncd ~/alphax-c-course/01-environment\npwd\nls -la",
            "language": "shell",
        },
        {
            "title": "Verify the compiler and debugger",
            "paragraphs": ("Check the available tools before writing code. Version output proves which executable is being used and helps reproduce a problem later.",),
            "code": "gcc --version\ngdb --version\nmake --version",
            "language": "shell",
            "points": (
                "Use a maintained compiler supplied by the operating system or an official toolchain.",
                "Do not disable warnings to make a build appear successful.",
                "Run practice programs as a normal user, not as administrator or root.",
            ),
        },
        {
            "title": "Write, compile and run a test program",
            "paragraphs": ("Create hello.c in the editor. The strict build command selects the C17 language version, enables useful diagnostics and writes an executable named hello only when compilation succeeds.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    puts(\"Hello from the AlphaX C lab!\");\n    return 0;\n}",
            "language": "c",
            "points": (
                "Save as hello.c.",
                "Compile: gcc -std=c17 -Wall -Wextra -Wpedantic hello.c -o hello",
                "Run on Linux/macOS: ./hello",
                "Expected output: Hello from the AlphaX C lab!",
            ),
        },
        {
            "title": "Understand the build flags",
            "paragraphs": ("-std=c17 selects a documented language version. -Wall and -Wextra enable high-value warnings, while -Wpedantic reports code that depends on non-standard extensions. -g adds debugging information without changing the source.",),
            "code": "gcc -std=c17 -Wall -Wextra -Wpedantic -g hello.c -o hello\ngdb ./hello",
            "language": "shell",
        },
        {
            "title": "Organise multi-file work",
            "paragraphs": ("As programs grow, separate public declarations into headers and implementations into source files. A Makefile can record build commands so every learner runs the same steps.",),
            "code": "project/\n├── include/\n│   └── calculator.h\n├── src/\n│   ├── calculator.c\n│   └── main.c\n├── tests/\n└── Makefile",
            "language": "text",
        },
        {
            "title": "Hands-on lab: interactive addition program",
            "paragraphs": ("Create add.c, validate two integer inputs, calculate the sum and print a labelled result. Invalid input must return a non-zero status instead of using uninitialised data.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    int first = 0;\n    int second = 0;\n\n    printf(\"Enter two integers: \" );\n    if (scanf(\"%d %d\", &first, &second) != 2) {\n        fprintf(stderr, \"Invalid input.\\n\");\n        return 1;\n    }\n\n    printf(\"Sum: %d\\n\", first + second);\n    return 0;\n}",
            "language": "c",
            "points": (
                "Compile with all warning flags.",
                "Test 5 and 7; expected result is 12.",
                "Test negative numbers and invalid text.",
                "Record the command, expected result and observed result.",
            ),
        },
        {
            "title": "Troubleshooting checklist",
            "points": (
                "Command not found: verify that the compiler is installed and the terminal is in the correct environment.",
                "File not found: run pwd and ls, then check spelling and extension.",
                "Compilation error: fix the first diagnostic before later messages.",
                "Permission denied: confirm that the compiler created the executable and run it with ./name.",
                "Unexpected behaviour: rebuild the saved file with -g and inspect it in a debugger.",
            ),
        },
        {
            "title": "Environment workflow and quick reference",
            "code": "# Create and enter a lesson folder\nmkdir lesson-name && cd lesson-name\n\n# Create or edit source\nnano program.c\n\n# Compile with warnings and debug information\ngcc -std=c17 -Wall -Wextra -Wpedantic -g program.c -o program\n\n# Run\n./program\n\n# Debug\ngdb ./program",
            "language": "shell",
            "points": ("Edit one focused change.", "Save and compile.", "Fix every warning.", "Run known tests.", "Record the result and commit the source."),
        },
    ),
    "Writing Your First C Program": (
        {
            "title": "The smallest complete C program",
            "paragraphs": ("A hosted C program begins in main. The standard input/output header declares functions such as printf and puts. Returning zero tells the operating system that the program completed successfully.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    printf(\"Hello, World!\\n\");\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Read the program line by line",
            "points": (
                "#include <stdio.h> supplies standard input/output declarations.",
                "int main(void) defines the entry point and promises an integer status.",
                "Braces group the statements that belong to the function.",
                "printf writes formatted output; \\n moves to the next line.",
                "return 0 reports success to the calling environment.",
            ),
        },
        {
            "title": "The four stages of compilation",
            "paragraphs": ("A build is a pipeline. Preprocessing expands directives such as #include. Compilation checks C syntax and semantics and produces assembly. Assembly creates object code. Linking combines object files and library references into the executable.",),
            "code": "# Inspect each stage when learning\ngcc -E hello.c -o hello.i\ngcc -S hello.i -o hello.s\ngcc -c hello.s -o hello.o\ngcc hello.o -o hello",
            "language": "shell",
        },
        {
            "title": "Compile and run",
            "code": "gcc -std=c17 -Wall -Wextra -Wpedantic hello.c -o hello\n./hello",
            "language": "shell",
            "points": ("No compiler output usually means a successful build.", "Expected program output: Hello, World!", "Change the source, save it and compile again before expecting the executable to change."),
        },
        {
            "title": "Output, escape sequences and comments",
            "paragraphs": ("A string literal is enclosed in double quotes. Escape sequences represent special characters. Comments should explain intent, assumptions or decisions rather than restating obvious syntax.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    // One line of course information.\n    printf(\"Course:\\tC Programming\\n\");\n    printf(\"Path:\\tBeginner to Advanced\\n\");\n    return 0;\n}",
            "language": "c",
            "points": ("\\n creates a newline.", "\\t creates a horizontal tab.", "// starts a line comment.", "/* ... */ creates a block comment."),
        },
        {
            "title": "Understand common compiler diagnostics",
            "paragraphs": ("A compiler message normally identifies the file, line, column and problem. Start with the first message because one missing semicolon or quote can cause several later diagnostics.",),
            "points": (
                "expected ';': inspect the preceding statement.",
                "implicit declaration: include the correct header and check spelling.",
                "undefined reference: ensure the required definition or library is linked.",
                "format warning: match each conversion specifier with the real argument type.",
                "unmatched brace or quote: compare opening and closing delimiters.",
            ),
        },
        {
            "title": "Hands-on lab: personalised greeting",
            "paragraphs": ("Create greet.c and print a greeting, learning goal and current year on separate lines. Then change the message and rebuild to prove that source and executable are different files.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    puts(\"Good morning, learner!\");\n    puts(\"Goal: build reliable C programs.\");\n    printf(\"Learning year: %d\\n\", 2026);\n    return 0;\n}",
            "language": "c",
            "points": ("Compile with warnings.", "Run and compare expected output.", "Introduce one syntax error deliberately, read the diagnostic, then correct it."),
        },
        {
            "title": "First-program workflow",
            "points": ("Create a .c file.", "Write one complete main function.", "Save before compiling.", "Compile with strict warnings.", "Correct diagnostics from first to last.", "Run with ./executable.", "Modify, rebuild and retest."),
        },
        {
            "title": "Quick reference",
            "code": "nano filename.c\ngcc -std=c17 -Wall -Wextra -Wpedantic filename.c -o program\n./program\necho $?    # display the previous program's exit status",
            "language": "shell",
        },
    ),
    "Data Types": (
        {
            "title": "Variables are typed storage",
            "paragraphs": (
                "A variable gives a meaningful name to a stored value. Its type controls the representation, supported operations, range and format used for input and output. In C, the compiler must know the type before the variable is used.",
                "Declaration introduces a name and type. Initialisation gives the object its first value. Assignment replaces a stored value later. Reading an uninitialised automatic variable is an error-prone operation with indeterminate results.",
            ),
            "code": "int age = 25;\ndouble temperature = 36.5;\nchar grade = 'A';\n\nage = 26;  /* assignment after initialisation */",
            "language": "c",
        },
        {
            "title": "Integer types and ranges",
            "paragraphs": ("C provides signed and unsigned variants of char, short, int, long and long long. The standard defines minimum ranges rather than one universal byte size. Use limits.h or fixed-width types from stdint.h when an interface requires a specific width.",),
            "code": "#include <limits.h>\n#include <stdio.h>\n\nint main(void) {\n    printf(\"int: %zu bytes, %d to %d\\n\",\n           sizeof(int), INT_MIN, INT_MAX);\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Floating-point and character types",
            "paragraphs": ("float, double and long double represent approximate real values with increasing implementation-defined precision. char stores one character-sized integer unit. A character literal uses single quotes; a string literal uses double quotes and includes a terminating null character.",),
            "code": "float price = 99.99f;\ndouble balance = 12345.6789;\nchar currency = '$';\nchar label[] = \"USD\";",
            "language": "c",
            "points": ("Use %f in printf for floating arguments because float is promoted to double.", "Use %lf with scanf when the destination is double.", "Use %c for one character and %s for a null-terminated string."),
        },
        {
            "title": "Naming, scope and initialisation",
            "points": (
                "Names may contain letters, digits and underscores but cannot begin with a digit.",
                "C names are case-sensitive.",
                "Do not use reserved keywords as identifiers.",
                "Prefer descriptive snake_case names such as device_count.",
                "Initialise variables close to their first use and keep their scope as small as practical.",
            ),
        },
        {
            "title": "Constants and enumerations",
            "paragraphs": ("const expresses that code should not modify an object through that name. Enumerations give readable names to related integer choices. Preprocessor macros can define compile-time text substitutions but do not have a C type.",),
            "code": "enum Severity { SEVERITY_LOW, SEVERITY_MEDIUM, SEVERITY_HIGH };\n\nconst double tax_rate = 0.18;\nenum Severity current = SEVERITY_HIGH;",
            "language": "c",
        },
        {
            "title": "Conversions and safe arithmetic",
            "paragraphs": ("C may convert operands automatically before an operation. Integer division discards the fractional part, narrowing conversions can lose data and signed overflow is undefined behaviour. Make deliberate conversions visible and validate the source range first.",),
            "code": "int completed = 7;\nint total = 9;\ndouble percentage = total == 0\n    ? 0.0\n    : 100.0 * (double) completed / (double) total;",
            "language": "c",
        },
        {
            "title": "Display values with correct formats",
            "code": "#include <stdio.h>\n\nint main(void) {\n    int year = 2026;\n    double price = 99.99;\n    char currency = '$';\n\n    printf(\"Year: %d\\n\", year);\n    printf(\"Price: %.2f %c\\n\", price, currency);\n    printf(\"Size of int: %zu bytes\\n\", sizeof(int));\n    return 0;\n}",
            "language": "c",
            "points": ("%d: int", "%u: unsigned int", "%zu: size_t", "%f: floating output", "%c: char", "%s: string"),
        },
        {
            "title": "Hands-on exercise: create and use variables",
            "paragraphs": ("Create variables_example.c, enter the program above, compile it, run it and then change every stored value. Add a Boolean-like status using stdbool.h and a long long identifier.",),
            "code": "nano variables_example.c\ngcc -std=c17 -Wall -Wextra -Wpedantic -Wconversion \\\n    variables_example.c -o variables_example\n./variables_example",
            "language": "shell",
            "points": ("Expected first line: Year: 2026", "Expected second line: Price: 99.99 $", "Test a negative value and a large value.", "Explain why each format specifier is correct."),
        },
        {
            "title": "Data-types workflow",
            "points": ("Identify what the value represents.", "Choose a type with a suitable range and precision.", "Declare and initialise the variable.", "Perform one clear operation.", "Print with the matching format.", "Compile with conversion warnings.", "Test boundaries as well as normal values."),
        },
        {
            "title": "Need help?",
            "points": ("Missing semicolon: inspect the previous line.", "Undeclared name: check spelling and scope.", "Unexpected value: confirm initialisation and conversion rules.", "Format warning: correct the specifier, not the warning setting.", "Overflow risk: inspect limits and validate before arithmetic."),
        },
    ),
    "Operators": (
        {
            "title": "Operators, operands and expressions",
            "paragraphs": ("An operator requests an operation, an operand supplies a value and an expression combines them to produce a result. Expressions can calculate data, compare values, update state or choose between alternatives.",),
            "code": "int total = price * quantity;\nint is_large = total >= 1000;",
            "language": "c",
        },
        {
            "title": "Arithmetic operators",
            "paragraphs": ("The arithmetic operators are +, -, *, / and %. Division between integers produces an integer result, while % produces the remainder and accepts integer operands only.",),
            "code": "int a = 10;\nint b = 3;\nprintf(\"sum=%d product=%d quotient=%d remainder=%d\\n\",\n       a + b, a * b, a / b, a % b);\nprintf(\"precise quotient=%.2f\\n\", (double) a / b);",
            "language": "c",
        },
        {
            "title": "Relational and equality operators",
            "paragraphs": ("<, <=, > and >= compare order; == and != compare equality. The result is 0 for false or 1 for true. Assignment = is not equality ==, even though assignment itself is also an expression in C.",),
            "code": "if (attempts == 0) {\n    puts(\"No attempts recorded\");\n}\nif (score >= 80 && score <= 100) {\n    puts(\"High score\");\n}",
            "language": "c",
        },
        {
            "title": "Logical operators and short-circuiting",
            "paragraphs": ("&& is true only when both operands are true; || is true when either is true; ! reverses truth. && and || short-circuit, so the right operand may not be evaluated. This is useful for guarding an operation such as division or pointer access.",),
            "code": "if (total != 0 && completed * 100 / total >= 80) {\n    puts(\"Target reached\");\n}",
            "language": "c",
        },
        {
            "title": "Assignment, increment and unary operators",
            "paragraphs": ("Compound assignments such as += and *= update a variable using its current value. Prefix increment changes a value before the surrounding expression uses it; postfix increment yields the old value before the change. Keep increments as standalone statements when clarity matters.",),
            "code": "int count = 0;\ncount += 5;\n++count;\nint negative = -count;\nint ready = !0;",
            "language": "c",
        },
        {
            "title": "Conditional and bitwise operators",
            "paragraphs": ("The conditional operator chooses one of two expressions. Bitwise &, |, ^, ~, << and >> manipulate integer bits and are used for masks and low-level interfaces; they are different from logical && and ||.",),
            "code": "const char *label = score >= 50 ? \"Pass\" : \"Retry\";\nunsigned permissions = 0x01U | 0x04U;\nint can_read = (permissions & 0x01U) != 0U;",
            "language": "c",
        },
        {
            "title": "Precedence, associativity and order of evaluation",
            "paragraphs": ("Precedence controls how operators group; associativity resolves operators at the same precedence level. It does not fully specify the order in which every operand is evaluated. Use parentheses for intent and never modify one scalar multiple times in an unsequenced expression.",),
            "code": "int first = 10 + 20 / 5 * 2;      /* 18 */\nint second = (10 + 20) / 5 * 2;  /* 12 */",
            "language": "c",
        },
        {
            "title": "Worked program: discount and tax",
            "code": "#include <stdio.h>\n\nint main(void) {\n    double price = 0.0;\n    double discount = 0.0;\n    double tax = 0.0;\n    if (scanf(\"%lf %lf %lf\", &price, &discount, &tax) != 3) return 1;\n    if (price < 0.0 || discount < 0.0 || tax < 0.0) return 1;\n\n    double discounted = price * (1.0 - discount / 100.0);\n    double final_price = discounted * (1.0 + tax / 100.0);\n    printf(\"Final price: %.2f\\n\", final_price);\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Hands-on exercise: BMI calculator",
            "paragraphs": ("Read weight in kilograms and height in centimetres, validate both are positive, convert height to metres and calculate BMI as weight divided by height squared.",),
            "code": "double height_m = height_cm / 100.0;\ndouble bmi = weight_kg / (height_m * height_m);\nprintf(\"BMI: %.2f\\n\", bmi);",
            "language": "c",
            "points": ("Test 70 kg and 175 cm; expected BMI is about 22.86.", "Reject zero height before division.", "Print intermediate values while debugging.", "Compile with -Wall -Wextra -Wconversion."),
        },
        {
            "title": "Operator mistakes and quick reference",
            "points": ("Use == for comparison and = for assignment.", "Cast before integer division when a fraction is required.", "Use parentheses to communicate grouping.", "Use % only with integers.", "Avoid ++ or -- multiple times in one expression.", "Distinguish bitwise & from logical &&."),
        },
    ),
    "Control Flow": (
        {
            "title": "Control flow turns data into decisions",
            "paragraphs": ("Control flow determines which statements execute and how often. Selection statements choose a path, loops repeat a task and jump statements alter the nearest loop, switch or function flow.",),
        },
        {
            "title": "if, else if and else",
            "paragraphs": ("An if condition is false when it evaluates to zero and true otherwise. An else-if chain tests conditions from top to bottom and executes the first matching branch. Always use braces so later edits cannot accidentally escape the intended block.",),
            "code": "if (score >= 80) {\n    puts(\"High\");\n} else if (score >= 50) {\n    puts(\"Medium\");\n} else {\n    puts(\"Low\");\n}",
            "language": "c",
        },
        {
            "title": "switch for discrete choices",
            "paragraphs": ("switch compares one integer-like controlling value against constant case labels. break prevents unintended fall-through. A default branch handles unsupported values.",),
            "code": "switch (choice) {\n    case 1:\n        puts(\"Create report\");\n        break;\n    case 2:\n        puts(\"View report\");\n        break;\n    default:\n        puts(\"Invalid choice\");\n        break;\n}",
            "language": "c",
        },
        {
            "title": "while and do-while loops",
            "paragraphs": ("while checks its condition before the first iteration. do-while checks after the body, so it always executes once. Both need a state change that can eventually make the condition false.",),
            "code": "int attempt = 1;\nwhile (attempt <= 3) {\n    printf(\"Attempt %d\\n\", attempt);\n    ++attempt;\n}\n\nint menu_choice;\ndo {\n    menu_choice = read_menu_choice();\n} while (menu_choice != 0);",
            "language": "c",
        },
        {
            "title": "for loops and nested loops",
            "paragraphs": ("A for loop places initialisation, continuation test and update together. It is useful when the iteration variable and boundary are clear. Nested loops commonly process tables, matrices and combinations, but their total work multiplies.",),
            "code": "for (int row = 1; row <= 3; ++row) {\n    for (int column = 1; column <= 3; ++column) {\n        printf(\"%d%c\", row * column, column == 3 ? '\\n' : ' ');\n    }\n}",
            "language": "c",
        },
        {
            "title": "break, continue and early return",
            "paragraphs": ("break exits the nearest loop or switch. continue skips the remainder of the current loop iteration. An early return can reject invalid input before the main work, reducing deep nesting.",),
            "code": "for (int value = 1; value <= 10; ++value) {\n    if (value == 3) continue;\n    if (value == 8) break;\n    printf(\"%d \", value);\n}",
            "language": "c",
        },
        {
            "title": "Validate input before branching",
            "code": "int number = 0;\nprintf(\"Enter an integer: \" );\nif (scanf(\"%d\", &number) != 1) {\n    fprintf(stderr, \"Invalid integer.\\n\");\n    return 1;\n}\n\nif (number > 0) puts(\"Positive\");\nelse if (number < 0) puts(\"Negative\");\nelse puts(\"Zero\");",
            "language": "c",
        },
        {
            "title": "Hands-on exercise: even/odd checker and repeater",
            "paragraphs": ("Read a bounded non-negative integer, report whether it is even or odd and use a loop to print Hello the requested number of times. Reject invalid, negative or excessively large values.",),
            "code": "if (number < 0 || number > 20) {\n    fprintf(stderr, \"Enter a value from 0 to 20.\\n\");\n    return 1;\n}\nputs(number % 2 == 0 ? \"Even\" : \"Odd\");\nfor (int count = 0; count < number; ++count) puts(\"Hello!\");",
            "language": "c",
            "points": ("Test 0, 1, 2, 20, -1 and invalid text.", "Write expected results before execution.", "Confirm every loop has a reachable stopping condition."),
        },
        {
            "title": "Control-flow workflow and troubleshooting",
            "points": ("List the decisions and repeated tasks.", "Write normal and boundary conditions.", "Choose if/switch and for/while deliberately.", "Trace state changes on paper.", "Compile with warnings.", "Test every branch.", "Investigate infinite loops by checking initial state, condition and update."),
        },
    ),
    "Functions and Recursion": (
        {
            "title": "Functions create reusable contracts",
            "paragraphs": ("A function combines a name, return type, parameters and implementation. Its interface explains what data it accepts and what result or side effect it provides. Small functions reduce repetition and allow one behaviour to be tested independently.",),
        },
        {
            "title": "Declaration, definition and call",
            "code": "#include <stdio.h>\n\nint add(int left, int right);  /* declaration */\n\nint main(void) {\n    int result = add(5, 3);    /* call */\n    printf(\"Sum: %d\\n\", result);\n    return 0;\n}\n\nint add(int left, int right) { /* definition */\n    return left + right;\n}",
            "language": "c",
            "points": ("The declaration and definition must have compatible types.", "Arguments initialise parameter objects.", "A non-void function must return a suitable value on every reachable path."),
        },
        {
            "title": "Parameters, return values and void functions",
            "paragraphs": ("C passes arguments by value: the parameter receives a copy. To modify a caller-owned object, pass its address and document whether NULL is allowed. A void function performs work without returning a value.",),
            "code": "void set_score(int *destination, int value) {\n    if (destination != NULL) {\n        *destination = value;\n    }\n}",
            "language": "c",
        },
        {
            "title": "Scope, lifetime and global state",
            "paragraphs": ("A local name is visible only in its block. An automatic local object's lifetime normally ends when the block ends. File-scope variables can create hidden dependencies, so prefer explicit parameters and return values unless shared state is genuinely required.",),
        },
        {
            "title": "Pass arrays with an explicit length",
            "paragraphs": ("An array parameter is adjusted to a pointer, so the function cannot recover the element count with sizeof. Pass the length separately and use const when the function only reads elements.",),
            "code": "double average(const int *values, size_t count) {\n    if (values == NULL || count == 0) return 0.0;\n    long long total = 0;\n    for (size_t i = 0; i < count; ++i) total += values[i];\n    return (double) total / count;\n}",
            "language": "c",
        },
        {
            "title": "Recursion needs progress and a base case",
            "paragraphs": ("A recursive function solves a problem using a smaller instance of the same problem. The base case returns without another recursive call, and every recursive path must move toward it. Each active call consumes stack space.",),
            "code": "unsigned long long factorial(unsigned int n) {\n    if (n <= 1U) return 1U;\n    return n * factorial(n - 1U);\n}",
            "language": "c",
            "points": ("factorial(5) expands through 5, 4, 3, 2 and 1.", "Validate an upper bound because results overflow.", "Prefer a loop when recursion adds cost without clarifying the solution."),
        },
        {
            "title": "Understand inefficient recursion",
            "paragraphs": ("The direct recursive Fibonacci definition repeats the same subproblems and grows exponentially. It is useful for tracing calls but not for large inputs. An iterative solution or memoisation avoids duplicated work.",),
            "code": "unsigned long long fibonacci(unsigned int n) {\n    unsigned long long previous = 0;\n    unsigned long long current = 1;\n    for (unsigned int i = 0; i < n; ++i) {\n        unsigned long long next = previous + current;\n        previous = current;\n        current = next;\n    }\n    return previous;\n}",
            "language": "c",
        },
        {
            "title": "Hands-on exercise: prime-number function",
            "paragraphs": ("Implement is_prime as a pure Boolean function, validate input in main and test primes, composites and boundary values. Avoid i * i overflow by using i <= n / i.",),
            "code": "#include <stdbool.h>\n\nbool is_prime(int n) {\n    if (n <= 1) return false;\n    for (int divisor = 2; divisor <= n / divisor; ++divisor) {\n        if (n % divisor == 0) return false;\n    }\n    return true;\n}",
            "language": "c",
            "points": ("Test -1, 0, 1, 2, 4, 17 and 29.", "Keep input/output outside the reusable function.", "Explain the function's preconditions and return value."),
        },
        {
            "title": "Functions and recursion workflow",
            "points": ("Write the function contract.", "Declare the interface.", "Implement one responsibility.", "Compile and test normal and boundary values.", "For recursion, identify base case, progress step and maximum depth.", "Use a debugger or trace table to follow calls."),
        },
        {
            "title": "Common mistakes",
            "points": ("Mismatched prototype and definition.", "Missing return on a non-void path.", "Wrong argument count or type.", "Returning an address to an expired local object.", "No recursive base case.", "Recursive input that does not move toward the base case.", "Deep recursion that exhausts the stack."),
        },
    ),
    "Coding Standards": (
        {
            "title": "Correct code must also be maintainable",
            "paragraphs": ("Coding standards are shared rules for naming, layout, interfaces, error handling and documentation. Consistent code is easier to review, test and change, and makes defects such as missing braces or confusing shadowed names more visible.",),
        },
        {
            "title": "Use meaningful, consistent names",
            "code": "int active_device_count = 0;\ndouble calculate_risk_score(double likelihood, double impact);\nconst size_t max_findings = 100U;",
            "language": "c",
            "points": ("Name the represented concept, not its temporary appearance.", "Use one naming convention consistently.", "Prefer verbs for functions and nouns for data.", "Avoid cryptic abbreviations outside small loop indices."),
        },
        {
            "title": "Indentation, braces and line length",
            "paragraphs": ("Indent nested blocks consistently and always use braces for control statements. Break long expressions at meaningful boundaries. Blank lines should separate logical ideas, not every statement.",),
            "code": "if (finding_count > 0) {\n    print_summary(findings, finding_count);\n} else {\n    puts(\"No findings recorded.\");\n}",
            "language": "c",
        },
        {
            "title": "Comments and documentation",
            "paragraphs": ("Comments should explain why a decision exists, which invariant is protected or why an unusual approach is safe. Public functions benefit from a short contract describing parameters, ownership, return values and failure behaviour.",),
            "code": "/* Returns false when output is NULL or score is outside 0..10.\n   On success, writes the normalised percentage to *output. */\nbool normalise_score(double score, double *output);",
            "language": "c",
        },
        {
            "title": "One function, one clear responsibility",
            "paragraphs": ("Long functions often mix input, validation, calculation and display. Split them into small operations with explicit contracts so each one can be tested. Avoid global variables when parameters and return values can communicate the dependency.",),
        },
        {
            "title": "Constants, headers and source organisation",
            "points": ("Replace unexplained magic numbers with typed constants or enums.", "Put public declarations behind include guards in headers.", "Keep internal helper functions static in their source file.", "Do not define mutable objects in headers.", "Group files by responsibility rather than by arbitrary size."),
        },
        {
            "title": "Warnings, formatting and static analysis",
            "paragraphs": ("Formatting tools make layout consistent; compiler warnings and static analysis find different classes of defects. A formatter does not prove correctness, and a clean build does not replace tests.",),
            "code": "clang-format -i program.c\ngcc -std=c17 -Wall -Wextra -Wpedantic -Wconversion \\\n    -Wshadow program.c -o program",
            "language": "shell",
        },
        {
            "title": "Worked example: clear rectangle program",
            "code": "#include <stdio.h>\n\nstatic int rectangle_area(int length, int width) {\n    return length * width;\n}\n\nint main(void) {\n    const int length = 5;\n    const int width = 3;\n    const int area = rectangle_area(length, width);\n\n    printf(\"Rectangle %d x %d has area %d.\\n\",\n           length, width, area);\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Hands-on exercise: refactor an untidy program",
            "paragraphs": ("Take a working program with vague names, inconsistent indentation, missing braces and duplicated calculation. Refactor it without changing behaviour, compile with warnings and compare the old and new output using the same test cases.",),
            "points": ("Rename variables and functions.", "Extract one reusable function.", "Replace magic numbers.", "Add a useful contract comment.", "Run clang-format.", "Confirm the diff changes structure, not behaviour."),
        },
        {
            "title": "Style review checklist",
            "points": ("Is each name meaningful?", "Are braces and indentation consistent?", "Does each function have one responsibility?", "Are inputs and errors handled explicitly?", "Do comments explain why?", "Are warnings fixed?", "Can another learner reproduce the build and tests?"),
        },
    ),
}
