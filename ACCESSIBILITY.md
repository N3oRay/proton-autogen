## Accessibility

Proton-Autogen aims to provide an accessible and inclusive experience for all users, regardless of their abilities, disabilities, or preferred interaction methods.

Accessibility is an ongoing part of the project's development. We strive to make Proton-Autogen usable through different interaction methods, including keyboard navigation, assistive technologies, and alternative input devices.

## Accessibility Goals

Our accessibility goals include:

    Keyboard Accessibility: All essential application features should be accessible without requiring a mouse.
    Screen Reader Compatibility: Graphical interface elements should expose meaningful labels, roles, states, and descriptions to assistive technologies.
    Visual Accessibility: The interface should remain usable with different display settings, themes, contrast levels, and text scaling.
    Motor Accessibility: Users should not be required to perform complex or time-sensitive interactions to complete essential tasks.
    Cognitive Accessibility: Interface messages, navigation, and workflows should remain clear, consistent, and predictable.
    Alternative Interaction Methods: Wherever practical, essential functionality should be available through both graphical and command-line interfaces.

## Graphical Interface (GTK)

Proton-Autogen uses GTK for its graphical interface.

We aim to follow GTK accessibility best practices and make appropriate use of the accessibility infrastructure provided by Linux desktop environments.

Our development considerations include:

    Providing accessible names and descriptions for interactive widgets.
    Using appropriate GTK widget roles and states.
    Supporting keyboard focus and logical tab navigation.
    Maintaining visible keyboard focus indicators.
    Avoiding unnecessary mouse-only interactions.
    Ensuring that dialogs and error messages communicate their purpose clearly.
    Respecting system accessibility settings whenever possible.

## Keyboard Navigation

Essential application workflows should be accessible using a keyboard.

We aim to provide:

    Logical keyboard navigation between interactive elements.
    Predictable focus order.
    Visible focus indicators.
    Appropriate keyboard shortcuts where useful.
    Keyboard-accessible dialogs, menus, and controls.

Mouse interaction should not be the only way to access essential functionality.

## Screen Readers and Assistive Technologies

We aim to maintain compatibility with Linux accessibility technologies, including:

    Orca Screen Reader.
    AT-SPI accessibility infrastructure.
    Accessibility features provided by GNOME and other GTK-compatible desktop environments.

Interactive elements should expose meaningful information to assistive technologies.

Where possible, important status changes, validation errors, and application feedback should be communicated in an accessible manner.

Actual compatibility may depend on the GTK version, desktop environment, and assistive technology configuration.

## Visual Accessibility

We aim to make the interface usable by people with different visual requirements.

Development considerations include:

    Respecting system-wide themes and color preferences.
    Maintaining sufficient text and interface contrast.
    Avoiding color as the only means of communicating information.
    Supporting larger text and display scaling.
    Using readable typography and clear visual hierarchy.
    Providing meaningful labels for icons and graphical controls.

## Command-Line Accessibility

Proton-Autogen also provides command-line functionality.

The command-line interface is an alternative way to interact with the application without relying exclusively on its graphical interface.

We aim to ensure that:

    Commands and options are clearly documented.
    Error messages provide useful explanations.
    Important information is available as text.
    Output remains understandable and structured.
    Essential operations do not unnecessarily depend on graphical interaction.

## File Manager Integration

Proton-Autogen integrates with Linux file managers, including Nautilus, Nemo, and Dolphin.

We aim to keep these integrations compatible with the accessibility features and interaction conventions of the respective desktop environments.

Availability and accessibility may vary depending on the file manager and desktop environment.

## Testing and Validation

Accessibility is an ongoing development objective.

Where practical, accessibility improvements should be evaluated through:

    Keyboard-only navigation.
    Screen reader testing.
    GTK accessibility inspection.
    Different display scaling settings.
    High-contrast and alternative themes.
    Different Linux desktop environments.

Accessibility testing is not currently a guarantee of full compliance with any particular accessibility standard.

## Known Limitations

Accessibility support may vary depending on:

    GTK and Python versions.
    The Linux distribution.
    The desktop environment.
    The selected theme.
    Installed assistive technologies.
    Third-party file manager integrations.

Some features may require additional accessibility improvements.

We welcome feedback and contributions that help identify and resolve these limitations.

## Reporting Accessibility Issues

If you encounter an accessibility problem, please report it through the project's GitHub issue tracker:

https://github.com/N3oRay/proton-autogen/issues

When reporting an issue, please include, where possible:

    A description of the accessibility problem.
    The affected application feature or interface.
    Your Linux distribution and desktop environment.
    Your GTK version.
    The assistive technology being used, if applicable.
    Steps to reproduce the problem.
    Any relevant screenshots or diagnostic information.

Please avoid including personal or sensitive information in reports.

## Contributing to Accessibility

Contributions that improve accessibility are welcome.

Examples include:

    Improving keyboard navigation.
    Adding missing accessible labels.
    Improving screen reader announcements.
    Improving visual contrast.
    Supporting text scaling.
    Simplifying complex interaction workflows.
    Improving documentation for assistive technology users.
    Adding accessibility tests.

Please refer to CONTRIBUTING.md for contribution guidelines.

## Accessibility Commitment

Proton-Autogen is an evolving open-source project.

We recognize that accessibility is not a one-time implementation task but an ongoing responsibility.

We welcome feedback from users with disabilities and contributors with accessibility expertise.

Our goal is to make Proton-Autogen increasingly accessible, inclusive, and usable across Linux desktop environments.

Project: Proton-Autogen
Repository: https://github.com/N3oRay/proton-autogen
License: MIT
