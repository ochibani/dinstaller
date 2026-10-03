#ifndef DISTRIBUTIONPAGE_H
#define DISTRIBUTIONPAGE_H

#include <QWidget>
#include <QVariantMap>
#include <QButtonGroup>
#include <QRadioButton>
#include <QLabel>
#include <QList>
#include <QStringList>

class DistributionPage : public QWidget
{
    Q_OBJECT

public:
    explicit DistributionPage( QWidget* parent = nullptr );

    QString selectedDistribution() const;
    void setConfiguration( const QVariantMap& configuration );

signals:
    void distributionSelected( const QString& distro );

private:
    struct DistroEntry
    {
        QString id;
        QString displayName;
        /* Executables the bootstrap must find on the live system. The entry is
         * only offered when every one of them resolves on PATH. */
        QStringList requiredExecutables;
        /* Groups of host files or directories the install steps read or copy
         * from. Each group lists alternative locations: the entry is offered
         * when at least one path in every group exists. */
        QList< QStringList > requiredPaths;
        /* Keys that must be present with a non-empty value in the live
         * system's /etc/os-release. The bootstrap reads these to pick the
         * release it installs, and aborts outright when one is missing. */
        QStringList requiredOsReleaseKeys;
        QString iconPath;
        QWidget* tile = nullptr;
        QRadioButton* radioButton = nullptr;
        QLabel* iconLabel = nullptr;
        QLabel* nameLabel = nullptr;
    };

    void setupUi();
    void detectRequirements();
    void autoSelectFirstAvailable();
    void retranslate();

    QButtonGroup* m_buttonGroup;
    QList<DistroEntry> m_entries;
    QVariantMap m_configuration;
    QLabel* m_titleLabel = nullptr;
};

#endif
