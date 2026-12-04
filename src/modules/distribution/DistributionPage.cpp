#include "DistributionPage.h"

#include "utils/Retranslator.h"

#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QFile>
#include <QStandardPaths>
#include <QApplication>
#include <QStyle>
#include <QDir>
#include <QLoggingCategory>

static constexpr int ICON_SIZE = 48;

DistributionPage::DistributionPage( QWidget* parent )
    : QWidget( parent )
    , m_buttonGroup( new QButtonGroup( this ) )
{
    /* The requirements below are what each distro's bootstrap actually invokes
     * on the live system, plus the host files the install steps copy from.
     * A tile is enabled only when every requirement is satisfied, so we never
     * offer a distribution whose install is known to fail. */
    m_entries = {
        { "arch",
          "Arch Linux",
          QStringList{ "pacman" }, /* invoked by scripts/bootstrap_calamares */
          QList< QStringList >{},
          QStringList{},
          ":/icons/arch.svg",
          nullptr,
          nullptr,
          nullptr,
          nullptr },
        { "debian",
          "Debian",
          QStringList{ "debootstrap" }, /* invoked by bootstrap/main.py */
          /* initialize_package_manager copies /etc/apt/sources.list, but
           * releases from bookworm on use the deb822 format under
           * sources.list.d instead, so either location satisfies it. */
          QList< QStringList >{ QStringList{ "/etc/apt/sources.list", "/etc/apt/sources.list.d" } },
          QStringList{ "VERSION_CODENAME" }, /* aborts bootstrap_debian() if absent */
          ":/icons/debian.svg",
          nullptr,
          nullptr,
          nullptr,
          nullptr },
        { "fedora",
          "Fedora",
          QStringList{ "dnf" }, /* invoked by bootstrap/main.py */
          QList< QStringList >{ QStringList{ "/etc/yum.repos.d" } }, /* copied by initialize_package_manager */
          /* bootstrap_fedora() uses VERSION_ID for dnf --releasever and fails fast
           * when it is missing; without it dnf leaves $releasever literal in the
           * copied repo URLs, so every mirror 404s. */
          QStringList{ "VERSION_ID" },
          ":/icons/fedora.svg",
          nullptr,
          nullptr,
          nullptr,
          nullptr }
    };

    setupUi();
    detectRequirements();
    autoSelectFirstAvailable();

    CALAMARES_RETRANSLATE_SLOT( &DistributionPage::retranslate );
}

void DistributionPage::setupUi()
{
    QVBoxLayout* mainLayout = new QVBoxLayout( this );
    mainLayout->setContentsMargins(
        QApplication::style()->pixelMetric( QStyle::PM_LayoutLeftMargin ),
        QApplication::style()->pixelMetric( QStyle::PM_LayoutTopMargin ),
        QApplication::style()->pixelMetric( QStyle::PM_LayoutRightMargin ),
        QApplication::style()->pixelMetric( QStyle::PM_LayoutBottomMargin ) );

    QLabel* titleLabel = new QLabel( this );
    QFont titleFont = titleLabel->font();
    titleFont.setPointSize( 12 );
    titleFont.setBold( true );
    titleLabel->setFont( titleFont );
    mainLayout->addWidget( titleLabel );

    m_titleLabel = titleLabel;
    m_titleLabel->setText( tr( "Please select your distribution:" ) );

    QGridLayout* gridLayout = new QGridLayout;
    gridLayout->setSpacing( 16 );

    constexpr int COLUMNS = 3;
    for ( int column = 0; column < COLUMNS; ++column )
        gridLayout->setColumnStretch( column, 1 );

    for ( int i = 0; i < m_entries.size(); ++i )
    {
        auto& entry = m_entries[i];

        QWidget* tile = new QWidget( this );
        tile->setCursor( Qt::PointingHandCursor );
        entry.tile = tile;

        QVBoxLayout* tileLayout = new QVBoxLayout( tile );
        tileLayout->setContentsMargins( 12, 12, 12, 12 );
        tileLayout->setSpacing( 8 );

        entry.iconLabel = new QLabel( tile );
        QPixmap pixmap( entry.iconPath );
        if ( !pixmap.isNull() )
        {
            entry.iconLabel->setPixmap(
                pixmap.scaled( ICON_SIZE, ICON_SIZE, Qt::KeepAspectRatio, Qt::SmoothTransformation ) );
        }
        entry.iconLabel->setFixedSize( ICON_SIZE, ICON_SIZE );
        entry.iconLabel->setAlignment( Qt::AlignHCenter | Qt::AlignVCenter );
        tileLayout->addWidget( entry.iconLabel, 0, Qt::AlignHCenter );

        QHBoxLayout* rowLayout = new QHBoxLayout;
        rowLayout->setSpacing( 8 );

        rowLayout->addStretch();

        entry.radioButton = new QRadioButton( tile );
        entry.radioButton->setText( QString() );
        QFont radioFont = entry.radioButton->font();
        radioFont.setPointSize( 11 );
        entry.radioButton->setFont( radioFont );
        m_buttonGroup->addButton( entry.radioButton, i );
        rowLayout->addWidget( entry.radioButton );

        entry.nameLabel = new QLabel( tile );
        QFont nameFont = entry.nameLabel->font();
        nameFont.setPointSize( 11 );
        entry.nameLabel->setFont( nameFont );
        rowLayout->addWidget( entry.nameLabel );

        rowLayout->addStretch();
        tileLayout->addLayout( rowLayout );

        gridLayout->addWidget( tile, i / COLUMNS, i % COLUMNS );

        connect( entry.radioButton, &QRadioButton::clicked, this, [this, i]() {
            emit distributionSelected( m_entries[i].id );
        } );
    }

    mainLayout->addLayout( gridLayout );

    mainLayout->addStretch();
    setLayout( mainLayout );
}

/* Reads the live system's /etc/os-release and returns the trimmed value of
 * @p key, or an empty string if the key is absent or has no value. Mirrors
 * the parsing bootstrap/main.py does before choosing a release. */
static QString
osReleaseValue( const QString& key )
{
    QFile osRelease( QStringLiteral( "/etc/os-release" ) );
    if ( !osRelease.open( QIODevice::ReadOnly | QIODevice::Text ) )
    {
        return QString();
    }

    const QString prefix = key + QLatin1Char( '=' );
    for ( const QByteArray& rawLine : osRelease.readAll().split( '\n' ) )
    {
        const QString line = QString::fromUtf8( rawLine ).trimmed();
        if ( line.startsWith( prefix ) )
        {
            QString value = line.mid( prefix.size() ).trimmed();
            value.remove( '"' );
            value.remove( '\'' );
            return value;
        }
    }
    return QString();
}

void DistributionPage::detectRequirements()
{
    for ( auto& entry : m_entries )
    {
        QStringList missing;

        for ( const QString& executable : entry.requiredExecutables )
        {
            if ( QStandardPaths::findExecutable( executable ).isEmpty() )
            {
                missing.append( executable );
            }
        }

        /* Every group must have at least one existing path; a group lists
         * alternative layouts, not a set of files all needed at once. */
        for ( const QStringList& alternatives : entry.requiredPaths )
        {
            bool anyFound = false;
            for ( const QString& path : alternatives )
            {
                if ( QFile::exists( path ) )
                {
                    anyFound = true;
                    break;
                }
            }
            if ( !anyFound )
            {
                missing.append( alternatives.join( QStringLiteral( " or " ) ) );
            }
        }

        for ( const QString& key : entry.requiredOsReleaseKeys )
        {
            if ( osReleaseValue( key ).isEmpty() )
            {
                missing.append( QStringLiteral( "os-release:%1" ).arg( key ) );
            }
        }

        const bool met = missing.isEmpty();

        /* Disable the whole tile, not just the radio button, so an
         * unavailable distribution cannot be clicked at all. */
        if ( entry.tile )
        {
            entry.tile->setEnabled( met );
        }
        if ( entry.radioButton )
        {
            entry.radioButton->setEnabled( met );
            entry.iconLabel->setEnabled( met );
        }

        cDebug() << "Distribution" << entry.id << "requirements"
                  << ( met ? QStringLiteral( "met" ) : QStringLiteral( "not met" ) );
        if ( !met )
        {
            cDebug() << "Distribution" << entry.id << "missing:" << missing.join( QStringLiteral( ", " ) );
        }
    }
}

void DistributionPage::autoSelectFirstAvailable()
{
    for ( auto& entry : m_entries )
    {
        if ( entry.radioButton && entry.radioButton->isEnabled() )
        {
            entry.radioButton->setChecked( true );
            emit distributionSelected( entry.id );
            break;
        }
    }
}

QString DistributionPage::selectedDistribution() const
{
    int id = m_buttonGroup->checkedId();
    if ( id >= 0 && id < m_entries.size() )
        return m_entries[id].id;
    return QString();
}

void DistributionPage::retranslate()
{
    m_titleLabel->setText( tr( "Please select your distribution:" ) );

    for ( auto& entry : m_entries )
    {
        QString translatedName;
        if ( entry.id == QLatin1String( "arch" ) )
            translatedName = tr( "Arch Linux" );
        else if ( entry.id == QLatin1String( "debian" ) )
            translatedName = tr( "Debian" );
        else if ( entry.id == QLatin1String( "fedora" ) )
            translatedName = tr( "Fedora" );
        else
            translatedName = entry.displayName;

        if ( entry.nameLabel )
        {
            entry.nameLabel->setText( translatedName );
        }
    }
}

void DistributionPage::setConfiguration( const QVariantMap& configuration )
{
    m_configuration = configuration;

    if ( configuration.contains( "iconPath" ) )
    {
        QString iconPath = configuration.value( "iconPath" ).toString();
        for ( auto& entry : m_entries )
        {
            QString filePath = iconPath + "/" + entry.id + ".svg";
            QPixmap pixmap( filePath );
            if ( !pixmap.isNull() && entry.iconLabel )
            {
                entry.iconLabel->setPixmap(
                    pixmap.scaled( ICON_SIZE, ICON_SIZE, Qt::KeepAspectRatio, Qt::SmoothTransformation ) );
            }
        }
    }
}
